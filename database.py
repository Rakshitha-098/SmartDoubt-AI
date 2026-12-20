import sqlite3

def create_database():
    conn = sqlite3.connect("students.db")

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

    # Add status column to an existing database if needed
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