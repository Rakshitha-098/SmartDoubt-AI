import sqlite3

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)

from database import create_database

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score


app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "students.db")

app.secret_key = os.environ.get(
    "SECRET_KEY", "change-this-to-a-long-random-secret"
)

FACULTY_USERNAME = os.environ.get("FACULTY_USERNAME", "faculty")
FACULTY_PASSWORD = os.environ.get("FACULTY_PASSWORD", "Faculty@123")

create_database(DB_PATH)


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def clean_text(text):
    return re.sub(r"\s+", " ", text.strip())


def is_duplicate(doubt):
    conn = get_db_connection()
    doubts = conn.execute(
        "SELECT doubt FROM doubts"
    ).fetchall()
    conn.close()

    if not doubts:
        return False

    existing = [row["doubt"] for row in doubts]
    existing.append(doubt)

    try:
        vectorizer = TfidfVectorizer()
        matrix = vectorizer.fit_transform(existing)

        similarities = (matrix[-1] @ matrix[:-1].T).toarray()[0]

        return any(score >= 0.85 for score in similarities)

    except ValueError:
        return False


def cluster_doubts():
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT id, doubt FROM doubts"
    ).fetchall()
    conn.close()

    if len(rows) < 2:
        return []

    doubts = [row["doubt"] for row in rows]

    try:
        vectorizer = TfidfVectorizer(stop_words="english")
        features = vectorizer.fit_transform(doubts)

        number_of_clusters = min(3, len(doubts))

        model = KMeans(
            n_clusters=number_of_clusters,
            random_state=42,
            n_init=10
        )

        labels = model.fit_predict(features)

        results = []

        for row, label in zip(rows, labels):
            results.append({
                "id": row["id"],
                "doubt": row["doubt"],
                "cluster": int(label) + 1
            })

        return results

    except ValueError:
        return []


@app.route("/")
def home():
    conn = get_db_connection()

    total = conn.execute(
        "SELECT COUNT(*) FROM doubts"
    ).fetchone()[0]

    conn.close()

    clusters = cluster_doubts()

    cluster_count = len(set(
        item["cluster"] for item in clusters
    ))

    return render_template(
        "index.html",
        total=total,
        cluster_count=cluster_count
    )


@app.route("/submit", methods=["POST"])
def submit():
    student_name = clean_text(request.form.get("student_name", ""))
    usn = clean_text(request.form.get("usn", ""))
    department = clean_text(request.form.get("department", ""))
    doubt = clean_text(request.form.get("doubt", ""))

    if not all([student_name, usn, department, doubt]):
        flash("Please fill in all fields.")
        return redirect(url_for("home"))

    if is_duplicate(doubt):
        return redirect(url_for("home", duplicate="yes"))

    conn = get_db_connection()

    conn.execute(
        """
        INSERT INTO doubts
        (student_name, usn, department, doubt)
        VALUES (?, ?, ?, ?)
        """,
        (student_name, usn, department, doubt)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("home", submitted="yes"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if (
            username == FACULTY_USERNAME
            and password == FACULTY_PASSWORD
        ):
            session["faculty_logged_in"] = True
            return redirect(url_for("faculty"))

        flash("Invalid username or password.")

    return render_template("login.html")


@app.route("/faculty")
def faculty():
    if not session.get("faculty_logged_in"):
        return redirect(url_for("login"))

    conn = get_db_connection()

    doubts = conn.execute(
        "SELECT * FROM doubts ORDER BY id DESC"
    ).fetchall()

    conn.close()

    clusters = cluster_doubts()

    return render_template(
        "faculty.html",
        doubts=doubts,
        clusters=clusters
    )


@app.route("/update_status/<int:doubt_id>", methods=["POST"])
def update_status(doubt_id):
    if not session.get("faculty_logged_in"):
        return redirect(url_for("login"))

    status = request.form.get("status", "Pending")

    if status not in ["Pending", "Resolved"]:
        flash("Invalid status.")
        return redirect(url_for("faculty"))

    conn = get_db_connection()

    conn.execute(
        "UPDATE doubts SET status = ? WHERE id = ?",
        (status, doubt_id)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("faculty"))


@app.route("/logout")
def logout():
    session.pop("faculty_logged_in", None)
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
