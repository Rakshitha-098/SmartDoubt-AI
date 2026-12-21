import os
import sqlite3


def create_database(db_path=None):

    if db_path is None:
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        db_path = os.path.join(BASE_DIR, "students.db")

    conn = sqlite3.connect(db_path)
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

    if "status" not in columns:
        cursor.execute(
            "ALTER TABLE doubts ADD COLUMN status TEXT DEFAULT 'Pending'"
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_database()
    print("Database updated successfully!")