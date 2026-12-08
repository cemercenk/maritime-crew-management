import sqlite3
from pathlib import Path
from datetime import date

DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS certificates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    crew_id INTEGER NOT NULL,
    certificate_name TEXT NOT NULL,
    certificate_number TEXT,
    issue_date TEXT NOT NULL,
    expiry_date TEXT NOT NULL,
    FOREIGN KEY (crew_id) REFERENCES crew(id)
)
""")

conn.commit()

HEADERS = [
    "Certificate ID",
    "Crew ID",
    "Crew Name",
    "Certificate Name",
    "Certificate Number",
    "Issue Date",
    "Expiry Date",
    "Days Remaining",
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


def valid_dates(issue, expiry):
    try:
        start = date.fromisoformat(issue)
        end = date.fromisoformat(expiry)

        return (
            start.isoformat() == issue
            and end.isoformat() == expiry
            and start <= end
        )

    except ValueError:
        return False


def certificate_status(expiry):
    remaining = (
        date.fromisoformat(expiry) - date.today()
    ).days

    if remaining < 0:
        return "EXPIRED"

    elif remaining <= 30:
        return "CRITICAL"

    elif remaining <= 90:
        return "WARNING"

    return "VALID"


def show_crew():
    cursor.execute("""
        SELECT id, full_name, rank, status
        FROM crew
        ORDER BY id
    """)

    print_table(
        ["Crew ID", "Full Name", "Rank", "Status"],
        cursor.fetchall()
    )


def add_certificate():
    show_crew()

    crew_id = input("\nCrew ID: ").strip()

    cursor.execute(
        "SELECT full_name FROM crew WHERE id = ?",
        (crew_id,)
    )

    crew = cursor.fetchone()

    if not crew:
        print("Crew not found.")
        return

    print("Selected crew:", crew[0])

    name = input("Certificate name: ").strip()
    number = input("Certificate number: ").strip()
    issue = input("Issue date (YYYY-MM-DD): ").strip()
    expiry = input("Expiry date (YYYY-MM-DD): ").strip()

    if not name:
        print("Certificate name is required.")
        return

    if not valid_dates(issue, expiry):
        print("Invalid dates.")
        print("Use YYYY-MM-DD format.")
        print("Expiry must not be before issue date.")
        return

    cursor.execute("""
        INSERT INTO certificates
        (crew_id, certificate_name, certificate_number,
         issue_date, expiry_date)
        VALUES (?, ?, ?, ?, ?)
    """, (
        crew_id,
        name,
        number,
        issue,
        expiry
    ))

    conn.commit()

    print("Certificate added successfully.")
    print("Certificate ID:", cursor.lastrowid)


def list_certificates(alerts_only=False, keyword=None):
    query = """
        SELECT certificates.id,
               crew.id,
               crew.full_name,
               certificates.certificate_name,
               certificates.certificate_number,
               certificates.issue_date,
               certificates.expiry_date
        FROM certificates
        JOIN crew ON certificates.crew_id = crew.id
    """

    parameters = ()

    if keyword is not None:
        query += """
            WHERE crew.full_name LIKE ?
               OR certificates.certificate_name LIKE ?
               OR certificates.certificate_number LIKE ?
        """

        parameters = (
            f"%{keyword}%",
            f"%{keyword}%",
            f"%{keyword}%"
        )

    query += " ORDER BY certificates.expiry_date"

    cursor.execute(query, parameters)

    records = []

    for record in cursor.fetchall():
        remaining = (
            date.fromisoformat(record[6]) - date.today()
        ).days

        if alerts_only and remaining > 90:
            continue

        records.append(
            record + (
                remaining,
                certificate_status(record[6])
            )
        )

    print_table(HEADERS, records)


def search_certificate():
    keyword = input(
        "Crew name, certificate name or number: "
    ).strip()

    list_certificates(keyword=keyword)


def update_certificate():
    list_certificates()

    cert_id = input("\nCertificate ID: ").strip()

    cursor.execute(
        "SELECT * FROM certificates WHERE id = ?",
        (cert_id,)
    )

    record = cursor.fetchone()

    if not record:
        print("Certificate not found.")
        return

    print("Press Enter to keep existing information.")

    name = input(
        f"Certificate name [{record[2]}]: "
    ).strip() or record[2]

    number = input(
        f"Certificate number [{record[3]}]: "
    ).strip() or record[3]

    issue = input(
        f"Issue date [{record[4]}]: "
    ).strip() or record[4]

    expiry = input(
        f"Expiry date [{record[5]}]: "
    ).strip() or record[5]

    if not valid_dates(issue, expiry):
        print("Invalid dates.")
        print("Use YYYY-MM-DD format.")
        return

    cursor.execute("""
        UPDATE certificates
        SET certificate_name = ?,
            certificate_number = ?,
            issue_date = ?,
            expiry_date = ?
        WHERE id = ?
    """, (
        name,
        number,
        issue,
        expiry,
        cert_id
    ))

    conn.commit()

    print("Certificate updated successfully.")


def delete_certificate():
    list_certificates()

    cert_id = input("\nCertificate ID: ").strip()

    cursor.execute(
        "SELECT * FROM certificates WHERE id = ?",
        (cert_id,)
    )

    record = cursor.fetchone()

    if not record:
        print("Certificate not found.")
        return

    print("Selected certificate:", record[2])

    if input("Confirm deletion (y/n): ").strip().lower() == "y":
        try:
            cursor.execute(
                "DELETE FROM certificates WHERE id = ?",
                (cert_id,)
            )

            conn.commit()

            print("Certificate deleted successfully.")

        except sqlite3.IntegrityError:
            conn.rollback()
            print("Certificate has related records.")

    else:
        print("Deletion cancelled.")


def main():
    while True:
        print("\nCERTIFICATE MANAGEMENT SYSTEM")
        print("=" * 40)
        print("1. List Certificates")
        print("2. Add Certificate")
        print("3. Expiry Alerts")
        print("4. Update Certificate")
        print("5. Delete Certificate")
        print("6. Search Certificate")
        print("7. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            list_certificates()

        elif choice == "2":
            add_certificate()

        elif choice == "3":
            list_certificates(alerts_only=True)

        elif choice == "4":
            update_certificate()

        elif choice == "5":
            delete_certificate()

        elif choice == "6":
            search_certificate()

        elif choice == "7":
            break

        else:
            print("Invalid option.")


if __name__ == "__main__":
    try:
        main()
    finally:
        conn.close()