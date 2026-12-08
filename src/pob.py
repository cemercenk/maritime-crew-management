import sqlite3
from pathlib import Path
from datetime import date, datetime

DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()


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


def fleet_records():
    cursor.execute("""
        SELECT v.id,
               v.name,
               v.imo,
               v.flag,
               v.capacity,
               COUNT(a.id),
               v.status
        FROM vessels v
        LEFT JOIN assignments a
            ON v.id = a.vessel_id
            AND a.status = 'Active'
        GROUP BY v.id
        ORDER BY v.name
    """)

    return cursor.fetchall()


def fleet_pob():
    records = []

    for record in fleet_records():
        vessel_id, name, imo, flag, capacity, pob, status = record

        if capacity and capacity > 0:
            available = capacity - pob
            occupancy = f"{pob / capacity * 100:.1f}%"
        else:
            available = "N/A"
            occupancy = "N/A"

        records.append((
            vessel_id,
            name,
            imo,
            flag,
            capacity,
            pob,
            available,
            occupancy,
            status
        ))

    print("\nFLEET POB OVERVIEW")
    print("Date:", date.today().isoformat())

    print_table(
        [
            "Vessel ID",
            "Vessel Name",
            "IMO",
            "Flag",
            "Capacity",
            "POB",
            "Available Slots",
            "Occupancy",
            "Status"
        ],
        records
    )


def select_vessel():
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
        SELECT id, name, imo, flag, capacity, status
        FROM vessels
        WHERE id = ?
    """, (vessel_id,))

    vessel = cursor.fetchone()

    if not vessel:
        print("Vessel not found.")
        return None

    return vessel


def vessel_pob():
    vessel = select_vessel()

    if not vessel:
        return

    cursor.execute("""
        SELECT c.id,
               c.full_name,
               c.nationality,
               a.position,
               a.sign_on_date
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        WHERE a.vessel_id = ?
          AND a.status = 'Active'
        ORDER BY c.full_name
    """, (vessel[0],))

    records = cursor.fetchall()
    capacity = vessel[4]
    pob = len(records)

    print("\nVESSEL POB MANIFEST")
    print("=" * 45)
    print("Vessel:", vessel[1])
    print("IMO:", vessel[2])
    print("Flag:", vessel[3])
    print("Date:", date.today().isoformat())
    print("Time:", datetime.now().strftime("%H:%M:%S"))

    print_table(
        [
            "Crew ID",
            "Full Name",
            "Nationality",
            "Position",
            "Sign On Date"
        ],
        records
    )

    print("\nTotal POB:", pob)
    print("Vessel capacity:", capacity)

    if capacity and capacity > 0:
        print("Available slots:", capacity - pob)
        print(f"Occupancy: {pob / capacity * 100:.1f}%")

        if pob > capacity:
            print("WARNING: Capacity exceeded.")
        elif pob == capacity:
            print("STATUS: Full capacity.")
        else:
            print("STATUS: Capacity available.")


def all_personnel_onboard():
    cursor.execute("""
        SELECT c.id,
               c.full_name,
               c.nationality,
               a.position,
               v.name,
               a.sign_on_date
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        JOIN vessels v ON a.vessel_id = v.id
        WHERE a.status = 'Active'
        ORDER BY v.name, c.full_name
    """)

    print("\nALL PERSONNEL ON BOARD")

    print_table(
        [
            "Crew ID",
            "Full Name",
            "Nationality",
            "Position",
            "Vessel",
            "Sign On Date"
        ],
        cursor.fetchall()
    )


def find_personnel():
    keyword = input(
        "Crew name, position or vessel: "
    ).strip()

    cursor.execute("""
        SELECT c.id,
               c.full_name,
               a.position,
               v.name,
               a.sign_on_date
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        JOIN vessels v ON a.vessel_id = v.id
        WHERE a.status = 'Active'
          AND (
              c.full_name LIKE ?
              OR a.position LIKE ?
              OR v.name LIKE ?
          )
        ORDER BY v.name, c.full_name
    """, (
        f"%{keyword}%",
        f"%{keyword}%",
        f"%{keyword}%"
    ))

    print_table(
        [
            "Crew ID",
            "Full Name",
            "Position",
            "Vessel",
            "Sign On Date"
        ],
        cursor.fetchall()
    )


def capacity_alerts():
    records = []

    for record in fleet_records():
        vessel_id, name, imo, flag, capacity, pob, status = record

        if not capacity or capacity <= 0:
            alert = "INVALID CAPACITY"
            occupancy = "N/A"

        else:
            percentage = pob / capacity * 100
            occupancy = f"{percentage:.1f}%"

            if pob > capacity:
                alert = "OVER CAPACITY"

            elif pob == capacity:
                alert = "FULL"

            elif percentage >= 90:
                alert = "WARNING"

            else:
                continue

        records.append((
            vessel_id,
            name,
            capacity,
            pob,
            occupancy,
            alert
        ))

    print("\nCAPACITY ALERTS")

    print_table(
        [
            "Vessel ID",
            "Vessel",
            "Capacity",
            "POB",
            "Occupancy",
            "Alert"
        ],
        records
    )


def fleet_summary():
    vessels = fleet_records()

    total_vessels = len(vessels)

    active_vessels = sum(
        1 for v in vessels if v[6] == "Active"
    )

    total_capacity = sum(
        v[4] for v in vessels
        if v[4] is not None and v[4] > 0
    )

    total_pob = sum(v[5] for v in vessels)

    cursor.execute("SELECT COUNT(*) FROM crew")
    total_crew = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM crew
        WHERE status = 'Available'
          AND id NOT IN (
              SELECT crew_id
              FROM assignments
              WHERE status = 'Active'
          )
    """)

    available_crew = cursor.fetchone()[0]

    print("\nFLEET PERSONNEL DASHBOARD")
    print("=" * 45)

    records = [
        ("Report Date", date.today().isoformat()),
        ("Total Vessels", total_vessels),
        ("Active Vessels", active_vessels),
        ("Total Crew Registered", total_crew),
        ("Available Crew", available_crew),
        ("Total Persons on Board", total_pob),
        ("Total Fleet Capacity", total_capacity)
    ]

    valid_capacity = all(
        v[4] is not None and v[4] > 0
        for v in vessels
    )

    if total_capacity > 0 and valid_capacity:
        records.append((
            "Available Fleet Slots",
            total_capacity - total_pob
        ))

        records.append((
            "Fleet Occupancy",
            f"{total_pob / total_capacity * 100:.1f}%"
        ))

    print_table(["Indicator", "Value"], records)


def nationality_summary():
    cursor.execute("""
        SELECT COALESCE(
                   NULLIF(TRIM(c.nationality), ''),
                   'Unknown'
               ),
               COUNT(a.id)
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        WHERE a.status = 'Active'
        GROUP BY 1
        ORDER BY COUNT(a.id) DESC
    """)

    print("\nONBOARD NATIONALITY SUMMARY")

    print_table(
        ["Nationality", "Personnel Count"],
        cursor.fetchall()
    )


def position_summary():
    cursor.execute("""
        SELECT a.position,
               COUNT(a.id)
        FROM assignments a
        WHERE a.status = 'Active'
        GROUP BY a.position
        ORDER BY COUNT(a.id) DESC
    """)

    print("\nONBOARD POSITION SUMMARY")

    print_table(
        ["Position", "Personnel Count"],
        cursor.fetchall()
    )


def main():
    while True:
        print("\nPERSONS ON BOARD MANAGEMENT SYSTEM")
        print("=" * 45)
        print("1. Fleet POB Overview")
        print("2. Vessel POB Manifest")
        print("3. All Personnel On Board")
        print("4. Find Personnel")
        print("5. Capacity Alerts")
        print("6. Fleet Personnel Dashboard")
        print("7. Nationality Summary")
        print("8. Position Summary")
        print("9. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            fleet_pob()

        elif choice == "2":
            vessel_pob()

        elif choice == "3":
            all_personnel_onboard()

        elif choice == "4":
            find_personnel()

        elif choice == "5":
            capacity_alerts()

        elif choice == "6":
            fleet_summary()

        elif choice == "7":
            nationality_summary()

        elif choice == "8":
            position_summary()

        elif choice == "9":
            break

        else:
            print("Invalid option.")


if __name__ == "__main__":
    try:
        main()
    finally:
        conn.close()