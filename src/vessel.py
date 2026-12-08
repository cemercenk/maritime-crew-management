import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"
conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS vessels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    imo TEXT UNIQUE,
    flag TEXT,
    vessel_type TEXT,
    capacity INTEGER,
    status TEXT DEFAULT 'Active'
)
""")
conn.commit()

HEADERS = [
    "Vessel ID", "Vessel Name", "IMO Number",
    "Flag", "Vessel Type", "Crew Capacity", "Status"
]


def print_table(headers, records):
    if not records:
        print("No vessels found.")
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


def list_vessels():
    cursor.execute("SELECT * FROM vessels ORDER BY id")
    print_table(HEADERS, cursor.fetchall())


def add_vessel():
    name = input("Vessel name: ").strip()
    imo = input("IMO number: ").strip()
    flag = input("Flag: ").strip()
    vessel_type = input("Vessel type: ").strip()

    try:
        capacity = int(input("Crew capacity: "))

        if not name or capacity <= 0:
            print("Invalid vessel information.")
            return

        cursor.execute("""
            INSERT INTO vessels
            (name, imo, flag, vessel_type, capacity)
            VALUES (?, ?, ?, ?, ?)
        """, (name, imo or None, flag, vessel_type, capacity))

        conn.commit()
        print("Vessel added successfully.")
        print("Vessel ID:", cursor.lastrowid)

    except ValueError:
        print("Invalid capacity.")

    except sqlite3.IntegrityError:
        conn.rollback()
        print("IMO number already exists.")


def search_vessel():
    keyword = input("Vessel name or IMO: ").strip()

    cursor.execute("""
        SELECT * FROM vessels
        WHERE name LIKE ? OR imo LIKE ?
        ORDER BY id
    """, (f"%{keyword}%", f"%{keyword}%"))

    print_table(HEADERS, cursor.fetchall())


def update_vessel():
    list_vessels()

    vessel_id = input("\nVessel ID: ").strip()

    cursor.execute(
        "SELECT * FROM vessels WHERE id = ?",
        (vessel_id,)
    )

    record = cursor.fetchone()

    if not record:
        print("Vessel not found.")
        return

    print("Press Enter to keep existing information.")

    name = input(f"Name [{record[1]}]: ").strip() or record[1]
    imo = input(f"IMO [{record[2]}]: ").strip() or record[2]
    flag = input(f"Flag [{record[3]}]: ").strip() or record[3]
    vessel_type = input(f"Type [{record[4]}]: ").strip() or record[4]
    status = input(f"Status [{record[6]}]: ").strip() or record[6]

    try:
        capacity = int(
            input(f"Capacity [{record[5]}]: ") or record[5]
        )

        if capacity <= 0:
            print("Invalid capacity.")
            return

        cursor.execute("""
            UPDATE vessels
            SET name = ?, imo = ?, flag = ?,
                vessel_type = ?, capacity = ?, status = ?
            WHERE id = ?
        """, (
            name, imo, flag, vessel_type,
            capacity, status, vessel_id
        ))

        conn.commit()
        print("Vessel updated successfully.")

    except ValueError:
        print("Invalid capacity.")

    except sqlite3.IntegrityError:
        conn.rollback()
        print("IMO number already exists.")


def delete_vessel():
    list_vessels()

    vessel_id = input("\nVessel ID: ").strip()

    cursor.execute(
        "SELECT * FROM vessels WHERE id = ?",
        (vessel_id,)
    )

    record = cursor.fetchone()

    if not record:
        print("Vessel not found.")
        return

    print("Selected vessel:", record[1])

    if input("Confirm deletion (y/n): ").lower() == "y":
        try:
            cursor.execute(
                "DELETE FROM vessels WHERE id = ?",
                (vessel_id,)
            )
            conn.commit()
            print("Vessel deleted successfully.")

        except sqlite3.IntegrityError:
            conn.rollback()
            print("Vessel has related records.")
    else:
        print("Deletion cancelled.")


def main():
    while True:
        print("\nVESSEL MANAGEMENT SYSTEM")
        print("=" * 40)
        print("1. List Vessels")
        print("2. Add Vessel")
        print("3. Search Vessel")
        print("4. Update Vessel")
        print("5. Delete Vessel")
        print("6. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            list_vessels()
        elif choice == "2":
            add_vessel()
        elif choice == "3":
            search_vessel()
        elif choice == "4":
            update_vessel()
        elif choice == "5":
            delete_vessel()
        elif choice == "6":
            break
        else:
            print("Invalid option.")


if __name__ == "__main__":
    try:
        main()
    finally:
        conn.close()