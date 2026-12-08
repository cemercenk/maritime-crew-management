import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS crew (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    rank TEXT NOT NULL,
    nationality TEXT,
    passport TEXT,
    status TEXT DEFAULT 'Available'
)
""")

conn.commit()

HEADERS = [
    "Crew ID",
    "Full Name",
    "Rank",
    "Nationality",
    "Passport Number",
    "Status"
]


def print_table(headers, records):
    if not records:
        print("No crew records found.")
        return

    rows = [
        [str(v) if v is not None else "" for v in row]
        for row in records
    ]

    widths = [
        max(len(h), max(len(r[i]) for r in rows))
        for i, h in enumerate(headers)
    ]

    def format_row(row):
        return " | ".join(
            v.ljust(w) for v, w in zip(row, widths)
        )

    print()
    print(format_row(headers))
    print("-" * (sum(widths) + 3 * (len(headers) - 1)))

    for row in rows:
        print(format_row(row))

    print(f"\nTotal records: {len(rows)}")


def list_crew():
    cursor.execute("SELECT * FROM crew ORDER BY id")
    print_table(HEADERS, cursor.fetchall())


def add_crew():
    name = input("Full name: ").strip()
    rank = input("Rank: ").strip()
    nationality = input("Nationality: ").strip()
    passport = input("Passport number: ").strip()

    if not name or not rank:
        print("Name and rank are required.")
        return

    cursor.execute("""
        INSERT INTO crew
        (full_name, rank, nationality, passport)
        VALUES (?, ?, ?, ?)
    """, (name, rank, nationality, passport))

    conn.commit()

    print("Crew added successfully.")
    print("Crew ID:", cursor.lastrowid)


def search_crew():
    keyword = input("Name, rank or passport: ").strip()

    cursor.execute("""
        SELECT * FROM crew
        WHERE full_name LIKE ?
           OR rank LIKE ?
           OR passport LIKE ?
        ORDER BY id
    """, (
        f"%{keyword}%",
        f"%{keyword}%",
        f"%{keyword}%"
    ))

    print_table(HEADERS, cursor.fetchall())


def update_crew():
    list_crew()

    crew_id = input("\nCrew ID: ").strip()

    cursor.execute(
        "SELECT * FROM crew WHERE id = ?",
        (crew_id,)
    )

    record = cursor.fetchone()

    if not record:
        print("Crew not found.")
        return

    print("Press Enter to keep existing information.")

    name = input(f"Full name [{record[1]}]: ").strip() or record[1]
    rank = input(f"Rank [{record[2]}]: ").strip() or record[2]
    nationality = input(f"Nationality [{record[3]}]: ").strip() or record[3]
    passport = input(f"Passport [{record[4]}]: ").strip() or record[4]
    status = input(f"Status [{record[5]}]: ").strip() or record[5]

    cursor.execute("""
        UPDATE crew
        SET full_name = ?,
            rank = ?,
            nationality = ?,
            passport = ?,
            status = ?
        WHERE id = ?
    """, (
        name,
        rank,
        nationality,
        passport,
        status,
        crew_id
    ))

    conn.commit()

    print("Crew updated successfully.")


def delete_crew():
    list_crew()

    crew_id = input("\nCrew ID: ").strip()

    cursor.execute(
        "SELECT * FROM crew WHERE id = ?",
        (crew_id,)
    )

    record = cursor.fetchone()

    if not record:
        print("Crew not found.")
        return

    print("Selected crew:", record[1])

    if input("Confirm deletion (y/n): ").strip().lower() == "y":
        try:
            cursor.execute(
                "DELETE FROM crew WHERE id = ?",
                (crew_id,)
            )

            conn.commit()

            print("Crew deleted successfully.")

        except sqlite3.IntegrityError:
            conn.rollback()
            print("Cannot delete crew with related records.")
            print("Check certificates and assignments first.")

    else:
        print("Deletion cancelled.")


def main():
    while True:
        print("\nMARITIME CREW MANAGEMENT SYSTEM")
        print("=" * 40)
        print("1. List Crew")
        print("2. Add Crew")
        print("3. Search Crew")
        print("4. Update Crew")
        print("5. Delete Crew")
        print("6. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            list_crew()

        elif choice == "2":
            add_crew()

        elif choice == "3":
            search_crew()

        elif choice == "4":
            update_crew()

        elif choice == "5":
            delete_crew()

        elif choice == "6":
            break

        else:
            print("Invalid option.")


if __name__ == "__main__":
    try:
        main()
    finally:
        conn.close()