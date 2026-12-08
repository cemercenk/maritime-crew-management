import sqlite3
from pathlib import Path
from datetime import date

DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    crew_id INTEGER NOT NULL,
    vessel_id INTEGER NOT NULL,
    position TEXT NOT NULL,
    sign_on_date TEXT NOT NULL,
    sign_off_date TEXT,
    status TEXT DEFAULT 'Active',
    FOREIGN KEY (crew_id) REFERENCES crew(id),
    FOREIGN KEY (vessel_id) REFERENCES vessels(id)
)
""")

cursor.execute("""
CREATE UNIQUE INDEX IF NOT EXISTS unique_active_assignment
ON assignments(crew_id)
WHERE status = 'Active'
""")

conn.commit()

HEADERS = [
    "Assignment ID",
    "Crew ID",
    "Crew Name",
    "Vessel ID",
    "Vessel Name",
    "Position",
    "Sign On Date",
    "Sign Off Date",
    "Status"
]


def print_table(headers, records):
    if not records:
        print("No matching records found.")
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


def valid_date(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def show_available_crew():
    cursor.execute("""
        SELECT id, full_name, rank, status
        FROM crew
        WHERE status = 'Available'
          AND id NOT IN (
              SELECT crew_id
              FROM assignments
              WHERE status = 'Active'
          )
        ORDER BY id
    """)

    print_table(
        ["Crew ID", "Full Name", "Rank", "Status"],
        cursor.fetchall()
    )


def show_available_vessels():
    cursor.execute("""
        SELECT v.id,
               v.name,
               v.capacity,
               COUNT(a.id),
               v.capacity - COUNT(a.id)
        FROM vessels v
        LEFT JOIN assignments a
            ON v.id = a.vessel_id
            AND a.status = 'Active'
        WHERE v.status = 'Active'
        GROUP BY v.id, v.name, v.capacity
        HAVING v.capacity > COUNT(a.id)
        ORDER BY v.id
    """)

    print_table(
        [
            "Vessel ID",
            "Vessel Name",
            "Capacity",
            "On Board",
            "Available Slots"
        ],
        cursor.fetchall()
    )


def list_assignments(active_only=False, keyword=None):
    query = """
        SELECT a.id,
               c.id,
               c.full_name,
               v.id,
               v.name,
               a.position,
               a.sign_on_date,
               a.sign_off_date,
               a.status
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        JOIN vessels v ON a.vessel_id = v.id
        WHERE 1 = 1
    """

    parameters = []

    if active_only:
        query += " AND a.status = 'Active'"

    if keyword is not None:
        query += """
            AND (
                c.full_name LIKE ?
                OR v.name LIKE ?
                OR a.position LIKE ?
            )
        """

        parameters.extend([
            f"%{keyword}%",
            f"%{keyword}%",
            f"%{keyword}%"
        ])

    query += " ORDER BY a.id"

    cursor.execute(query, parameters)

    print_table(HEADERS, cursor.fetchall())


def assign_crew():
    print("\nAVAILABLE CREW")
    show_available_crew()

    crew_id = input("\nCrew ID: ").strip()

    cursor.execute("""
        SELECT full_name, rank, status
        FROM crew
        WHERE id = ?
    """, (crew_id,))

    crew = cursor.fetchone()

    if not crew:
        print("Crew not found.")
        return

    if crew[2] != "Available":
        print("Crew member is not available.")
        return

    print("Selected crew:", crew[0])

    print("\nAVAILABLE VESSELS")
    show_available_vessels()

    vessel_id = input("\nVessel ID: ").strip()

    cursor.execute("""
        SELECT name, capacity, status
        FROM vessels
        WHERE id = ?
    """, (vessel_id,))

    vessel = cursor.fetchone()

    if not vessel:
        print("Vessel not found.")
        return

    if vessel[2] != "Active":
        print("Vessel is not active.")
        return

    print("Selected vessel:", vessel[0])

    position = input(
        f"Position [{crew[1]}]: "
    ).strip() or crew[1]

    if not position:
        print("Position is required.")
        return

    today = date.today().isoformat()

    sign_on = input(
        f"Sign on date [{today}]: "
    ).strip() or today

    if not valid_date(sign_on):
        print("Invalid date. Use YYYY-MM-DD.")
        return

    if sign_on > today:
        print("Sign on date cannot be in the future.")
        return

    print("\nASSIGNMENT SUMMARY")
    print("Crew:", crew[0])
    print("Vessel:", vessel[0])
    print("Position:", position)
    print("Sign on:", sign_on)

    if input("Confirm assignment (y/n): ").strip().lower() != "y":
        print("Assignment cancelled.")
        return

    try:
        conn.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT status FROM crew WHERE id = ?
        """, (crew_id,))

        current_crew = cursor.fetchone()

        if not current_crew or current_crew[0] != "Available":
            conn.rollback()
            print("Crew member is not available.")
            return

        cursor.execute("""
            SELECT id
            FROM assignments
            WHERE crew_id = ?
              AND status = 'Active'
        """, (crew_id,))

        if cursor.fetchone():
            conn.rollback()
            print("Crew already has an active assignment.")
            return

        cursor.execute("""
            SELECT capacity, status
            FROM vessels
            WHERE id = ?
        """, (vessel_id,))

        current_vessel = cursor.fetchone()

        if not current_vessel or current_vessel[1] != "Active":
            conn.rollback()
            print("Vessel is not available.")
            return

        cursor.execute("""
            SELECT COUNT(*)
            FROM assignments
            WHERE vessel_id = ?
              AND status = 'Active'
        """, (vessel_id,))

        on_board = cursor.fetchone()[0]

        if current_vessel[0] is None or on_board >= current_vessel[0]:
            conn.rollback()
            print("Vessel crew capacity is full.")
            return

        cursor.execute("""
            SELECT MAX(sign_off_date)
            FROM assignments
            WHERE crew_id = ?
              AND status = 'Completed'
        """, (crew_id,))

        last_sign_off = cursor.fetchone()[0]

        if last_sign_off and sign_on < last_sign_off:
            conn.rollback()
            print("Sign on overlaps previous assignment.")
            return

        cursor.execute("""
            INSERT INTO assignments
            (
                crew_id,
                vessel_id,
                position,
                sign_on_date,
                status
            )
            VALUES (?, ?, ?, ?, 'Active')
        """, (
            crew_id,
            vessel_id,
            position,
            sign_on
        ))

        assignment_id = cursor.lastrowid

        cursor.execute("""
            UPDATE crew
            SET status = 'On Board'
            WHERE id = ?
        """, (crew_id,))

        conn.commit()

        print("Crew assigned successfully.")
        print("Assignment ID:", assignment_id)

    except sqlite3.Error as error:
        conn.rollback()
        print("Assignment failed:", error)


def sign_off_crew():
    print("\nACTIVE ASSIGNMENTS")
    list_assignments(active_only=True)

    assignment_id = input(
        "\nAssignment ID: "
    ).strip()

    cursor.execute("""
        SELECT a.crew_id,
               c.full_name,
               v.name,
               a.sign_on_date,
               a.status
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        JOIN vessels v ON a.vessel_id = v.id
        WHERE a.id = ?
    """, (assignment_id,))

    record = cursor.fetchone()

    if not record:
        print("Assignment not found.")
        return

    if record[4] != "Active":
        print("Assignment is already completed.")
        return

    print("Crew:", record[1])
    print("Vessel:", record[2])
    print("Sign on date:", record[3])

    today = date.today().isoformat()

    sign_off = input(
        f"Sign off date [{today}]: "
    ).strip() or today

    if not valid_date(sign_off):
        print("Invalid date. Use YYYY-MM-DD.")
        return

    if sign_off < record[3]:
        print("Sign off cannot be before sign on.")
        return

    if sign_off > today:
        print("Sign off cannot be in the future.")
        return

    if input("Confirm sign off (y/n): ").strip().lower() != "y":
        print("Sign off cancelled.")
        return

    try:
        conn.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            UPDATE assignments
            SET sign_off_date = ?,
                status = 'Completed'
            WHERE id = ?
              AND status = 'Active'
        """, (sign_off, assignment_id))

        if cursor.rowcount != 1:
            conn.rollback()
            print("Assignment is no longer active.")
            return

        cursor.execute("""
            UPDATE crew
            SET status = 'Available'
            WHERE id = ?
        """, (record[0],))

        conn.commit()

        print("Crew signed off successfully.")
        print("Assignment history preserved.")
        print("Crew status: Available")

    except sqlite3.Error as error:
        conn.rollback()
        print("Sign off failed:", error)


def search_assignment():
    keyword = input(
        "Crew name, vessel name or position: "
    ).strip()

    list_assignments(keyword=keyword)


def vessel_crew_list():
    cursor.execute("""
        SELECT id, name, capacity, status
        FROM vessels
        ORDER BY id
    """)

    print_table(
        ["Vessel ID", "Vessel Name", "Capacity", "Status"],
        cursor.fetchall()
    )

    vessel_id = input("\nVessel ID: ").strip()

    cursor.execute("""
        SELECT name, capacity
        FROM vessels
        WHERE id = ?
    """, (vessel_id,))

    vessel = cursor.fetchone()

    if not vessel:
        print("Vessel not found.")
        return

    cursor.execute("""
        SELECT a.id,
               c.id,
               c.full_name,
               c.nationality,
               a.position,
               a.sign_on_date
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        WHERE a.vessel_id = ?
          AND a.status = 'Active'
        ORDER BY c.full_name
    """, (vessel_id,))

    records = cursor.fetchall()

    print("\nVESSEL CREW LIST")
    print("Vessel:", vessel[0])

    print_table(
        [
            "Assignment ID",
            "Crew ID",
            "Full Name",
            "Nationality",
            "Position",
            "Sign On Date"
        ],
        records
    )

    print("Total crew on board:", len(records))
    print("Vessel capacity:", vessel[1])

    if vessel[1] is not None:
        print("Available slots:", vessel[1] - len(records))


def crew_history():
    cursor.execute("""
        SELECT id, full_name, rank, status
        FROM crew
        ORDER BY id
    """)

    print_table(
        ["Crew ID", "Full Name", "Rank", "Status"],
        cursor.fetchall()
    )

    crew_id = input("\nCrew ID: ").strip()

    cursor.execute("""
        SELECT a.id,
               c.id,
               c.full_name,
               v.id,
               v.name,
               a.position,
               a.sign_on_date,
               a.sign_off_date,
               a.status
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        JOIN vessels v ON a.vessel_id = v.id
        WHERE a.crew_id = ?
        ORDER BY a.sign_on_date DESC
    """, (crew_id,))

    print_table(HEADERS, cursor.fetchall())


def main():
    while True:
        print("\nCREW ASSIGNMENT MANAGEMENT SYSTEM")
        print("=" * 45)
        print("1. List All Assignments")
        print("2. List Active Assignments")
        print("3. Assign Crew / Sign On")
        print("4. Sign Off Crew")
        print("5. Search Assignment")
        print("6. Vessel Crew List")
        print("7. Crew Assignment History")
        print("8. Available Crew")
        print("9. Available Vessels")
        print("10. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            list_assignments()

        elif choice == "2":
            list_assignments(active_only=True)

        elif choice == "3":
            assign_crew()

        elif choice == "4":
            sign_off_crew()

        elif choice == "5":
            search_assignment()

        elif choice == "6":
            vessel_crew_list()

        elif choice == "7":
            crew_history()

        elif choice == "8":
            show_available_crew()

        elif choice == "9":
            show_available_vessels()

        elif choice == "10":
            break

        else:
            print("Invalid option.")


if __name__ == "__main__":
    try:
        main()
    finally:
        conn.close()