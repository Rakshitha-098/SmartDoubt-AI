import os
import re
import sqlite3

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans


app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "students.db")

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "smart-doubt-ai-secret-key-change-this"
)

FACULTY_USERNAME = os.environ.get("FACULTY_USERNAME", "faculty")
FACULTY_PASSWORD = os.environ.get("FACULTY_PASSWORD", "Faculty@123")


# Create and update the database safely
def create_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS doubts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT,
            usn TEXT,
            department TEXT,
            doubt TEXT NOT NULL,
            status TEXT DEFAULT 'Pending'
        )
    """)

    cursor.execute("PRAGMA table_info(doubts)")
    columns = [column[1] for column in cursor.fetchall()]

    required_columns = {
        "student_name": "TEXT",
        "usn": "TEXT",
        "department": "TEXT",
        "doubt": "TEXT",
        "status": "TEXT DEFAULT 'Pending'"
    }

    for column, definition in required_columns.items():
        if column not in columns:
            cursor.execute(
                f"ALTER TABLE doubts ADD COLUMN {column} {definition}"
            )

    cursor.execute("""
        UPDATE doubts
        SET status = 'Pending'
        WHERE status IS NULL OR status = ''
    """)

    conn.commit()
    conn.close()


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def clean_text(value):
    return re.sub(r"\s+", " ", value.strip())


# Check whether a similar doubt already exists
def is_duplicate(doubt):
    conn = get_db_connection()

    rows = conn.execute(
        "SELECT doubt FROM doubts WHERE doubt IS NOT NULL"
    ).fetchall()

    conn.close()

    existing = [row["doubt"] for row in rows if row["doubt"]]

    if not existing:
        return False

    try:
        vectorizer = TfidfVectorizer()
        matrix = vectorizer.fit_transform(existing + [doubt])

        similarities = (
            matrix[-1] @ matrix[:-1].T
        ).toarray()[0]

        return any(score >= 0.85 for score in similarities)

    except ValueError:
        return False


# Group similar doubts using KMeans
def cluster_doubts():
    conn = get_db_connection()

    rows = conn.execute(
        "SELECT id, doubt FROM doubts WHERE doubt IS NOT NULL"
    ).fetchall()

    conn.close()

    if len(rows) < 2:
        return {}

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

        results = {}

        for row, label in zip(rows, labels):
            cluster_name = f"Cluster {int(label) + 1}"

            if cluster_name not in results:
                results[cluster_name] = []

            results[cluster_name].append(row["doubt"])

        return results

    except ValueError:
        return {}


# Student home page
@app.route("/")
def home():
    conn = get_db_connection()

    doubts = conn.execute(
        "SELECT * FROM doubts ORDER BY id DESC"
    ).fetchall()

    total = len(doubts)
    conn.close()

    clusters = cluster_doubts()

    return render_template(
        "index.html",
        doubts=doubts,
        clusters=clusters,
        total=total,
        cluster_count=len(clusters)
    )


# Student submits a doubt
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
        (student_name, usn, department, doubt, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        (student_name, usn, department, doubt, "Pending")
    )

    conn.commit()
    conn.close()

    return redirect(url_for("home", submitted="yes"))


# Faculty login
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


# Faculty dashboard
@app.route("/faculty")
def faculty():
    if not session.get("faculty_logged_in"):
        return redirect(url_for("login"))

    conn = get_db_connection()

    doubts = conn.execute(
        "SELECT * FROM doubts ORDER BY id DESC"
    ).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) FROM doubts"
    ).fetchone()[0]

    pending = conn.execute(
        "SELECT COUNT(*) FROM doubts WHERE status = 'Pending'"
    ).fetchone()[0]

    in_progress = conn.execute(
        "SELECT COUNT(*) FROM doubts WHERE status = 'In Progress'"
    ).fetchone()[0]

    resolved = conn.execute(
        "SELECT COUNT(*) FROM doubts WHERE status = 'Resolved'"
    ).fetchone()[0]

    conn.close()

    clusters = cluster_doubts()

    return render_template(
        "faculty.html",
        doubts=doubts,
        clusters=clusters,
        total=total,
        pending=pending,
        in_progress=in_progress,
        resolved=resolved
    )


# Faculty updates doubt status
@app.route("/update_status/<int:doubt_id>", methods=["POST"])
def update_status(doubt_id):
    if not session.get("faculty_logged_in"):
        return redirect(url_for("login"))

    status = request.form.get("status", "")

    if status not in ["Pending", "In Progress", "Resolved"]:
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


# Faculty logout
@app.route("/logout")
def logout():
    session.pop("faculty_logged_in", None)
    return redirect(url_for("login"))


if __name__ == "__main__":
    create_database()
    app.run(debug=True)