import sqlite3
from pathlib import Path
from datetime import date

DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS crew_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vessel_id INTEGER NOT NULL,
    outgoing_crew_id INTEGER,
    incoming_crew_id INTEGER,
    position TEXT NOT NULL,
    change_date TEXT NOT NULL,
    port TEXT NOT NULL,
    transport TEXT,
    notes TEXT,
    status TEXT DEFAULT 'Planned',
    completed_date TEXT,
    FOREIGN KEY (vessel_id) REFERENCES vessels(id),
    FOREIGN KEY (outgoing_crew_id) REFERENCES crew(id),
    FOREIGN KEY (incoming_crew_id) REFERENCES crew(id)
)
""")

conn.commit()

HEADERS = [
    "Change ID",
    "Vessel",
    "Outgoing Crew",
    "Incoming Crew",
    "Position",
    "Change Date",
    "Port",
    "Transport",
    "Notes",
    "Status",
    "Completed Date"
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


def show_vessels():
    cursor.execute("""
        SELECT id, name, capacity, status
        FROM vessels
        WHERE status = 'Active'
        ORDER BY id
    """)

    print_table(
        ["Vessel ID", "Vessel Name", "Capacity", "Status"],
        cursor.fetchall()
    )


def show_onboard_crew(vessel_id):
    cursor.execute("""
        SELECT c.id,
               c.full_name,
               a.position,
               a.sign_on_date
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        WHERE a.vessel_id = ?
          AND a.status = 'Active'
        ORDER BY c.full_name
    """, (vessel_id,))

    print_table(
        ["Crew ID", "Full Name", "Position", "Sign On"],
        cursor.fetchall()
    )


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


def list_changes(status=None, keyword=None, upcoming=False):
    query = """
        SELECT cc.id,
               v.name,
               outgoing.full_name,
               incoming.full_name,
               cc.position,
               cc.change_date,
               cc.port,
               cc.transport,
               cc.notes,
               cc.status,
               cc.completed_date
        FROM crew_changes cc
        JOIN vessels v ON cc.vessel_id = v.id
        LEFT JOIN crew outgoing
            ON cc.outgoing_crew_id = outgoing.id
        LEFT JOIN crew incoming
            ON cc.incoming_crew_id = incoming.id
        WHERE 1 = 1
    """

    parameters = []

    if status:
        query += " AND cc.status = ?"
        parameters.append(status)

    if keyword is not None:
        query += """
            AND (
                v.name LIKE ?
                OR outgoing.full_name LIKE ?
                OR incoming.full_name LIKE ?
                OR cc.port LIKE ?
                OR cc.position LIKE ?
            )
        """

        parameters.extend([f"%{keyword}%"] * 5)

    if upcoming:
        query += " AND cc.change_date >= ?"
        parameters.append(date.today().isoformat())

    query += " ORDER BY cc.change_date, cc.id"

    cursor.execute(query, parameters)
    print_table(HEADERS, cursor.fetchall())


def validate_plan(
    vessel_id,
    outgoing_id,
    incoming_id,
    change_date,
    exclude_id=None
):
    if not outgoing_id and not incoming_id:
        return "Select at least one crew member."

    if outgoing_id and outgoing_id == incoming_id:
        return "Incoming and outgoing crew cannot be the same."

    cursor.execute("""
        SELECT status
        FROM vessels
        WHERE id = ?
    """, (vessel_id,))

    vessel = cursor.fetchone()

    if not vessel or vessel[0] != "Active":
        return "Vessel is not available."

    if outgoing_id:
        cursor.execute("""
            SELECT sign_on_date
            FROM assignments
            WHERE crew_id = ?
              AND vessel_id = ?
              AND status = 'Active'
        """, (outgoing_id, vessel_id))

        assignment = cursor.fetchone()

        if not assignment:
            return "Outgoing crew is not on board this vessel."

        if change_date < assignment[0]:
            return "Change date is before sign on date."

    if incoming_id:
        cursor.execute("""
            SELECT status
            FROM crew
            WHERE id = ?
        """, (incoming_id,))

        incoming = cursor.fetchone()

        if not incoming or incoming[0] != "Available":
            return "Incoming crew is not available."

        cursor.execute("""
            SELECT id
            FROM assignments
            WHERE crew_id = ?
              AND status = 'Active'
        """, (incoming_id,))

        if cursor.fetchone():
            return "Incoming crew has an active assignment."

    for crew_id in (outgoing_id, incoming_id):
        if not crew_id:
            continue

        query = """
            SELECT id
            FROM crew_changes
            WHERE status = 'Planned'
              AND (
                  outgoing_crew_id = ?
                  OR incoming_crew_id = ?
              )
        """

        parameters = [crew_id, crew_id]

        if exclude_id is not None:
            query += " AND id != ?"
            parameters.append(exclude_id)

        cursor.execute(query, parameters)

        if cursor.fetchone():
            return "Crew member already has a planned change."

    return None


def plan_crew_change():
    print("\nACTIVE VESSELS")
    show_vessels()

    vessel_id = input("\nVessel ID: ").strip()

    cursor.execute("""
        SELECT name, status
        FROM vessels
        WHERE id = ?
    """, (vessel_id,))

    vessel = cursor.fetchone()

    if not vessel or vessel[1] != "Active":
        print("Vessel is not available.")
        return

    print("Selected vessel:", vessel[0])

    print("\nOUTGOING CREW")
    show_onboard_crew(vessel_id)

    outgoing_id = input(
        "Outgoing Crew ID (Enter to skip): "
    ).strip() or None

    print("\nINCOMING CREW")
    show_available_crew()

    incoming_id = input(
        "Incoming Crew ID (Enter to skip): "
    ).strip() or None

    try:
        outgoing_id = int(outgoing_id) if outgoing_id else None
        incoming_id = int(incoming_id) if incoming_id else None

        for crew_id in (outgoing_id, incoming_id):
            if crew_id is not None and crew_id <= 0:
                raise ValueError

    except ValueError:
        print("Invalid crew ID.")
        return

    default_position = ""

    if outgoing_id:
        cursor.execute("""
            SELECT position
            FROM assignments
            WHERE crew_id = ?
              AND vessel_id = ?
              AND status = 'Active'
        """, (outgoing_id, vessel_id))

        record = cursor.fetchone()

        if record:
            default_position = record[0]

    elif incoming_id:
        cursor.execute("""
            SELECT rank
            FROM crew
            WHERE id = ?
        """, (incoming_id,))

        record = cursor.fetchone()

        if record:
            default_position = record[0]

    position = input(
        f"Position [{default_position}]: "
    ).strip() or default_position

    today = date.today().isoformat()

    change_date = input(
        f"Planned change date [{today}]: "
    ).strip() or today

    if not valid_date(change_date):
        print("Invalid date. Use YYYY-MM-DD.")
        return

    if change_date < today:
        print("Planned date cannot be in the past.")
        return

    port = input("Port / Location: ").strip()
    transport = input("Transport method: ").strip()
    notes = input("Additional notes: ").strip()

    if not position or not port:
        print("Position and port are required.")
        return

    print("\nCREW CHANGE SUMMARY")
    print("Vessel:", vessel[0])
    print("Outgoing Crew ID:", outgoing_id or "-")
    print("Incoming Crew ID:", incoming_id or "-")
    print("Position:", position)
    print("Change date:", change_date)
    print("Port:", port)
    print("Transport:", transport)

    if input("Confirm plan (y/n): ").strip().lower() != "y":
        print("Planning cancelled.")
        return

    try:
        conn.execute("BEGIN IMMEDIATE")

        error = validate_plan(
            vessel_id,
            outgoing_id,
            incoming_id,
            change_date
        )

        if error:
            conn.rollback()
            print(error)
            return

        cursor.execute("""
            INSERT INTO crew_changes (
                vessel_id,
                outgoing_crew_id,
                incoming_crew_id,
                position,
                change_date,
                port,
                transport,
                notes,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Planned')
        """, (
            vessel_id,
            outgoing_id,
            incoming_id,
            position,
            change_date,
            port,
            transport,
            notes
        ))

        change_id = cursor.lastrowid

        conn.commit()

        print("Crew change planned successfully.")
        print("Crew Change ID:", change_id)

    except sqlite3.Error as error:
        conn.rollback()
        print("Planning failed:", error)


def update_crew_change():
    list_changes(status="Planned")

    change_id = input("\nCrew Change ID: ").strip()

    cursor.execute("""
        SELECT vessel_id,
               outgoing_crew_id,
               incoming_crew_id,
               position,
               change_date,
               port,
               transport,
               notes,
               status
        FROM crew_changes
        WHERE id = ?
    """, (change_id,))

    record = cursor.fetchone()

    if not record:
        print("Crew change not found.")
        return

    if record[8] != "Planned":
        print("Only planned changes can be updated.")
        return

    print("Press Enter to keep existing information.")

    position = input(
        f"Position [{record[3]}]: "
    ).strip() or record[3]

    change_date = input(
        f"Change date [{record[4]}]: "
    ).strip() or record[4]

    port = input(
        f"Port [{record[5]}]: "
    ).strip() or record[5]

    transport = input(
        f"Transport [{record[6]}]: "
    ).strip() or record[6]

    notes = input(
        f"Notes [{record[7]}]: "
    ).strip() or record[7]

    if not valid_date(change_date):
        print("Invalid date.")
        return

    if change_date < date.today().isoformat():
        print("Planned date cannot be in the past.")
        return

    try:
        conn.execute("BEGIN IMMEDIATE")

        error = validate_plan(
            record[0],
            record[1],
            record[2],
            change_date,
            exclude_id=change_id
        )

        if error:
            conn.rollback()
            print(error)
            return

        cursor.execute("""
            UPDATE crew_changes
            SET position = ?,
                change_date = ?,
                port = ?,
                transport = ?,
                notes = ?
            WHERE id = ?
              AND status = 'Planned'
        """, (
            position,
            change_date,
            port,
            transport,
            notes,
            change_id
        ))

        if cursor.rowcount != 1:
            conn.rollback()
            print("Crew change is no longer planned.")
            return

        conn.commit()
        print("Crew change updated successfully.")

    except sqlite3.Error as error:
        conn.rollback()
        print("Update failed:", error)


def complete_crew_change():
    print("\nPLANNED CREW CHANGES")
    list_changes(status="Planned")

    change_id = input("\nCrew Change ID: ").strip()

    cursor.execute("""
        SELECT id
        FROM crew_changes
        WHERE id = ?
          AND status = 'Planned'
    """, (change_id,))

    if not cursor.fetchone():
        print("Planned crew change not found.")
        return

    today = date.today().isoformat()

    actual_date = input(
        f"Actual change date [{today}]: "
    ).strip() or today

    if not valid_date(actual_date):
        print("Invalid date.")
        return

    if actual_date > today:
        print("Actual date cannot be in the future.")
        return

    if input("Complete crew change (y/n): ").strip().lower() != "y":
        print("Operation cancelled.")
        return

    try:
        conn.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT vessel_id,
                   outgoing_crew_id,
                   incoming_crew_id,
                   position,
                   status
            FROM crew_changes
            WHERE id = ?
        """, (change_id,))

        record = cursor.fetchone()

        if not record or record[4] != "Planned":
            raise ValueError("Crew change is no longer planned.")

        vessel_id = record[0]
        outgoing_id = record[1]
        incoming_id = record[2]
        position = record[3]

        error = validate_plan(
            vessel_id,
            outgoing_id,
            incoming_id,
            actual_date,
            exclude_id=change_id
        )

        if error:
            raise ValueError(error)

        if outgoing_id:
            cursor.execute("""
                UPDATE assignments
                SET sign_off_date = ?,
                    status = 'Completed'
                WHERE crew_id = ?
                  AND vessel_id = ?
                  AND status = 'Active'
            """, (
                actual_date,
                outgoing_id,
                vessel_id
            ))

            if cursor.rowcount != 1:
                raise ValueError("Outgoing assignment not found.")

            cursor.execute("""
                UPDATE crew
                SET status = 'Available'
                WHERE id = ?
            """, (outgoing_id,))

        if incoming_id:
            cursor.execute("""
                SELECT capacity
                FROM vessels
                WHERE id = ?
            """, (vessel_id,))

            capacity = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COUNT(*)
                FROM assignments
                WHERE vessel_id = ?
                  AND status = 'Active'
            """, (vessel_id,))

            onboard = cursor.fetchone()[0]

            if capacity is None or onboard >= capacity:
                raise ValueError("Vessel capacity is full.")

            cursor.execute("""
                SELECT MAX(sign_off_date)
                FROM assignments
                WHERE crew_id = ?
                  AND status = 'Completed'
            """, (incoming_id,))

            last_sign_off = cursor.fetchone()[0]

            if last_sign_off and actual_date < last_sign_off:
                raise ValueError(
                    "Incoming crew has overlapping assignment history."
                )

            cursor.execute("""
                INSERT INTO assignments (
                    crew_id,
                    vessel_id,
                    position,
                    sign_on_date,
                    status
                )
                VALUES (?, ?, ?, ?, 'Active')
            """, (
                incoming_id,
                vessel_id,
                position,
                actual_date
            ))

            cursor.execute("""
                UPDATE crew
                SET status = 'On Board'
                WHERE id = ?
            """, (incoming_id,))

        cursor.execute("""
            UPDATE crew_changes
            SET status = 'Completed',
                completed_date = ?
            WHERE id = ?
              AND status = 'Planned'
        """, (
            actual_date,
            change_id
        ))

        conn.commit()

        print("Crew change completed successfully.")

        if outgoing_id:
            print("Outgoing crew signed off.")
            print("Outgoing crew status: Available")

        if incoming_id:
            print("Incoming crew signed on.")
            print("Incoming crew status: On Board")

        print("Assignment history preserved.")
        print("All records updated successfully.")

    except (sqlite3.Error, ValueError) as error:
        conn.rollback()
        print("Crew change failed:", error)
        print("No partial changes were saved.")


def cancel_crew_change():
    list_changes(status="Planned")

    change_id = input("\nCrew Change ID: ").strip()

    cursor.execute("""
        SELECT status
        FROM crew_changes
        WHERE id = ?
    """, (change_id,))

    record = cursor.fetchone()

    if not record:
        print("Crew change not found.")
        return

    if record[0] != "Planned":
        print("Only planned changes can be cancelled.")
        return

    if input("Confirm cancellation (y/n): ").strip().lower() != "y":
        print("Operation cancelled.")
        return

    cursor.execute("""
        UPDATE crew_changes
        SET status = 'Cancelled'
        WHERE id = ?
          AND status = 'Planned'
    """, (change_id,))

    if cursor.rowcount != 1:
        conn.rollback()
        print("Crew change is no longer planned.")
        return

    conn.commit()

    print("Crew change cancelled successfully.")
    print("Historical record preserved.")


def search_crew_change():
    keyword = input(
        "Crew name, vessel, position or port: "
    ).strip()

    list_changes(keyword=keyword)


def overdue_changes():
    cursor.execute("""
        SELECT cc.id,
               v.name,
               outgoing.full_name,
               incoming.full_name,
               cc.change_date,
               cc.port,
               cc.status
        FROM crew_changes cc
        JOIN vessels v ON cc.vessel_id = v.id
        LEFT JOIN crew outgoing
            ON cc.outgoing_crew_id = outgoing.id
        LEFT JOIN crew incoming
            ON cc.incoming_crew_id = incoming.id
        WHERE cc.status = 'Planned'
          AND cc.change_date < ?
        ORDER BY cc.change_date
    """, (date.today().isoformat(),))

    records = []

    for record in cursor.fetchall():
        days_overdue = (
            date.today() - date.fromisoformat(record[4])
        ).days

        records.append(record + (days_overdue,))

    print_table(
        [
            "Change ID",
            "Vessel",
            "Outgoing Crew",
            "Incoming Crew",
            "Planned Date",
            "Port",
            "Status",
            "Days Overdue"
        ],
        records
    )


def main():
    while True:
        print("\nCREW CHANGE MANAGEMENT SYSTEM")
        print("=" * 45)
        print("1. List All Crew Changes")
        print("2. List Planned Changes")
        print("3. Plan Crew Change")
        print("4. Update Crew Change")
        print("5. Complete Crew Change")
        print("6. Cancel Crew Change")
        print("7. Search Crew Change")
        print("8. Upcoming Crew Changes")
        print("9. Overdue Crew Changes")
        print("10. Completed Crew Changes")
        print("11. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            list_changes()

        elif choice == "2":
            list_changes(status="Planned")

        elif choice == "3":
            plan_crew_change()

        elif choice == "4":
            update_crew_change()

        elif choice == "5":
            complete_crew_change()

        elif choice == "6":
            cancel_crew_change()

        elif choice == "7":
            search_crew_change()

        elif choice == "8":
            list_changes(
                status="Planned",
                upcoming=True
            )

        elif choice == "9":
            overdue_changes()

        elif choice == "10":
            list_changes(status="Completed")

        elif choice == "11":
            break

        else:
            print("Invalid option.")


if __name__ == "__main__":
    try:
        main()
    finally:
        conn.close()