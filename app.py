from flask import Flask, render_template, request, redirect, url_url_for, session # pyright: ignore[reportMissingImports]
import sqlite3
import re
from database import create_database
from sklearn.feature_extraction.text import TfidfVectorizer # type: ignore
from sklearn.pipeline import FeatureUnion # type: ignore
from sklearn.cluster import KMeans # type: ignore
from sklearn.metrics import silhouette_score # type: ignore
import sqlite3
import re
from database import create_database

app = Flask(__name__)
app.secret_key = "change-this-to-a-long-random-secret"

create_database()


def get_db_connection():
    conn = sqlite3.connect("students.db")
    conn.row_factory = sqlite3.Row
    return conn


# Standardize common academic abbreviations
def preprocess_text(text):
    text = text.lower().strip()

    replacements = {
        r"\bml\b": "machine learning",
        r"\bdbms\b": "database management system",
        r"\bos\b": "operating system",
        r"\baiml\b": "artificial intelligence machine learning",
        r"\bai\b": "artificial intelligence",
    }

    for pattern, replacement in replacements.items():
        text = re.sub(pattern, replacement, text)

    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# Organize similar academic doubts
def cluster_doubts(doubts):
    clusters = {}

    if len(doubts) < 3:
        return clusters

    original_texts = [row["doubt"] for row in doubts]
    cleaned_texts = [preprocess_text(text) for text in original_texts]

    # Avoid clustering if there are too few distinct questions
    if len(set(cleaned_texts)) < 3:
        return clusters

    # Combine word and character TF-IDF features
    vectorizer = FeatureUnion([
        ("word", TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True
        )),
        ("character", TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 5),
            sublinear_tf=True
        ))
    ])

    try:
        features = vectorizer.fit_transform(cleaned_texts)

        maximum_clusters = min(4, len(cleaned_texts) - 1)

        best_model = None
        best_score = -1

        # Select the cluster count using silhouette score
        for k in range(2, maximum_clusters + 1):
            model = KMeans(
                n_clusters=k,
                random_state=42,
                n_init=20
            )

            labels = model.fit_predict(features)

            if len(set(labels)) < 2:
                continue

            score = silhouette_score(
                features,
                labels,
                metric="cosine"
            )

            if score > best_score:
                best_score = score
                best_model = model

        if best_model is None:
            return clusters

        labels = best_model.labels_

        for i, label in enumerate(labels):
            name = f"Cluster {label + 1}"
            clusters.setdefault(name, []).append(original_texts[i])

    except ValueError:
        return {}

    return clusters


@app.route('/')
def home():
    conn = get_db_connection()
    doubts = conn.execute(
        "SELECT * FROM doubts ORDER BY id"
    ).fetchall()
    conn.close()

    clusters = cluster_doubts(doubts)

    return render_template(
        "index.html",
        doubts=doubts,
        clusters=clusters
    )


@app.route('/submit', methods=['POST'])
def submit():
    student_name = request.form.get('student_name', '').strip()
    usn = request.form.get('usn', '').strip()
    department = request.form.get('department', '').strip()
    doubt = request.form.get('doubt', '').strip()

    if doubt:
        conn = get_db_connection()

        existing = conn.execute(
            "SELECT doubt FROM doubts"
        ).fetchall()

        is_duplicate = False

        if existing:
            old_texts = [
                preprocess_text(row["doubt"])
                for row in existing
            ]

            new_text = preprocess_text(doubt)

            vectorizer = TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(2, 5)
            )

            features = vectorizer.fit_transform(
                old_texts + [new_text]
            )

            similarities = (
                features[-1] @ features[:-1].T
            ).toarray()[0]

            if max(similarities) >= 0.75:
                is_duplicate = True

        if not is_duplicate:
            conn.execute(
                """INSERT INTO doubts
                (student_name, usn, department, doubt)
                VALUES (?, ?, ?, ?)""",
                (student_name, usn, department, doubt)
            )
            conn.commit()

        conn.close()

        if is_duplicate:
            def url_for(arg1, duplicate):
                ...

            return redirect(url_for('home', duplicate='yes'))
    return redirect(url_for('home'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if username == 'faculty' and password == 'Faculty@123':
            session['faculty_logged_in'] = True
            return redirect(url_for('faculty')) # type: ignore

        return render_template(
            'login.html',
            error='Invalid username or password'
        )

    return render_template('login.html')
@app.route('/faculty')
def faculty():
    if not session.get('faculty_logged_in'):
        return redirect(url_for('login')) # type: ignore

    conn = get_db_connection()
    try:
        doubts = conn.execute(
            "SELECT * FROM doubts ORDER BY id DESC"
        ).fetchall()

        counts = conn.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
                SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved
            FROM doubts
        """).fetchone()
    finally:
        conn.close()

    return render_template(
        "faculty.html",
        doubts=doubts,
        total=counts["total"],
        pending=counts["pending"] or 0,
        in_progress=counts["in_progress"] or 0,
        resolved=counts["resolved"] or 0
    )


@app.route('/update_status/<int:doubt_id>', methods=['POST'])
def update_status(doubt_id):

    if not session.get('faculty_logged_in'):
        return redirect(url_for('login')) # type: ignore

    status = request.form.get('status')

    allowed_statuses = ['Pending', 'In Progress', 'Resolved']

    if status in allowed_statuses:
        conn = get_db_connection()

        conn.execute(
            "UPDATE doubts SET status = ? WHERE id = ?",
            (status, doubt_id)
        )

        conn.commit()
        conn.close()

    return redirect(url_for('faculty')) # type: ignore


@app.route('/logout')
def logout():
    session.pop('faculty_logged_in', None)
    return redirect(url_for('login')) # type: ignore


if __name__ == '__main__':
    app.run(debug=True)
