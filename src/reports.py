import sqlite3
import csv
from pathlib import Path
from datetime import date, datetime

DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"
REPORT_DIR = DB_PATH.parent / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")
cursor = conn.cursor()

QUERIES = {
    "Crew": """
        SELECT id AS "Crew ID",
               full_name AS "Full Name",
               rank AS "Rank",
               nationality AS "Nationality",
               passport AS "Passport Number",
               status AS "Status"
        FROM crew
        ORDER BY full_name
    """,

    "Vessels": """
        SELECT id AS "Vessel ID",
               name AS "Vessel Name",
               imo AS "IMO Number",
               flag AS "Flag",
               vessel_type AS "Vessel Type",
               capacity AS "Capacity",
               status AS "Status"
        FROM vessels
        ORDER BY name
    """,

    "Certificates": """
        SELECT cert.id AS "Certificate ID",
               c.id AS "Crew ID",
               c.full_name AS "Crew Name",
               cert.certificate_name AS "Certificate",
               cert.certificate_number AS "Certificate Number",
               cert.issue_date AS "Issue Date",
               cert.expiry_date AS "Expiry Date",
               CAST(
                   julianday(cert.expiry_date)
                   - julianday(date('now', 'localtime'))
                   AS INTEGER
               ) AS "Days Remaining",
               CASE
                   WHEN cert.expiry_date < date('now', 'localtime')
                       THEN 'EXPIRED'
                   WHEN cert.expiry_date <= date('now', 'localtime', '+30 days')
                       THEN 'CRITICAL'
                   WHEN cert.expiry_date <= date('now', 'localtime', '+90 days')
                       THEN 'WARNING'
                   ELSE 'VALID'
               END AS "Status"
        FROM certificates cert
        JOIN crew c ON cert.crew_id = c.id
        ORDER BY cert.expiry_date
    """,

    "Certificate Alerts": """
        SELECT c.full_name AS "Crew Name",
               cert.certificate_name AS "Certificate",
               cert.certificate_number AS "Certificate Number",
               cert.expiry_date AS "Expiry Date",
               CAST(
                   julianday(cert.expiry_date)
                   - julianday(date('now', 'localtime'))
                   AS INTEGER
               ) AS "Days Remaining",
               CASE
                   WHEN cert.expiry_date < date('now', 'localtime')
                       THEN 'EXPIRED'
                   WHEN cert.expiry_date <= date('now', 'localtime', '+30 days')
                       THEN 'CRITICAL'
                   ELSE 'WARNING'
               END AS "Status"
        FROM certificates cert
        JOIN crew c ON cert.crew_id = c.id
        WHERE cert.expiry_date <= date('now', 'localtime', '+90 days')
        ORDER BY cert.expiry_date
    """,

    "Assignments": """
        SELECT a.id AS "Assignment ID",
               c.id AS "Crew ID",
               c.full_name AS "Crew Name",
               v.name AS "Vessel Name",
               a.position AS "Position",
               a.sign_on_date AS "Sign On Date",
               a.sign_off_date AS "Sign Off Date",
               a.status AS "Status"
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        JOIN vessels v ON a.vessel_id = v.id
        ORDER BY a.id
    """,

    "Crew Changes": """
        SELECT cc.id AS "Change ID",
               v.name AS "Vessel Name",
               outgoing.full_name AS "Outgoing Crew",
               incoming.full_name AS "Incoming Crew",
               cc.position AS "Position",
               cc.change_date AS "Planned Date",
               cc.port AS "Port",
               cc.transport AS "Transport",
               cc.notes AS "Notes",
               cc.status AS "Status",
               cc.completed_date AS "Completed Date"
        FROM crew_changes cc
        JOIN vessels v ON cc.vessel_id = v.id
        LEFT JOIN crew outgoing
            ON cc.outgoing_crew_id = outgoing.id
        LEFT JOIN crew incoming
            ON cc.incoming_crew_id = incoming.id
        ORDER BY cc.change_date
    """,

    "Fleet POB": """
        SELECT v.id AS "Vessel ID",
               v.name AS "Vessel Name",
               v.capacity AS "Capacity",
               COUNT(a.id) AS "POB",
               v.capacity - COUNT(a.id) AS "Available Slots",
               CASE
                   WHEN v.capacity > 0 THEN
                       ROUND(COUNT(a.id) * 100.0 / v.capacity, 2)
                   ELSE NULL
               END AS "Occupancy (%)",
               v.status AS "Status"
        FROM vessels v
        LEFT JOIN assignments a
            ON v.id = a.vessel_id
            AND a.status = 'Active'
        GROUP BY v.id
        ORDER BY v.name
    """,

    "Onboard Manifest": """
        SELECT v.name AS "Vessel Name",
               v.imo AS "IMO Number",
               c.id AS "Crew ID",
               c.full_name AS "Full Name",
               c.nationality AS "Nationality",
               a.position AS "Position",
               a.sign_on_date AS "Sign On Date"
        FROM assignments a
        JOIN crew c ON a.crew_id = c.id
        JOIN vessels v ON a.vessel_id = v.id
        WHERE a.status = 'Active'
        ORDER BY v.name, c.full_name
    """
}


def get_report(report_name):
    cursor.execute(QUERIES[report_name])

    headers = [
        column[0]
        for column in cursor.description
    ]

    records = cursor.fetchall()

    return headers, records


def print_table(headers, records):
    if not records:
        print("No records found.")
        return

    rows = [
        [str(value) if value is not None else "" for value in row]
        for row in records
    ]

    widths = [
        max(len(header), max(len(row[i]) for row in rows))
        for i, header in enumerate(headers)
    ]

    def format_row(row):
        return " | ".join(
            value.ljust(width)
            for value, width in zip(row, widths)
        )

    print()
    print(format_row(headers))
    print("-" * (sum(widths) + 3 * (len(headers) - 1)))

    for row in rows:
        print(format_row(row))

    print(f"\nTotal records: {len(records)}")


def select_report():
    report_names = list(QUERIES.keys())

    print("\nAVAILABLE REPORTS")
    print("=" * 40)

    for index, name in enumerate(report_names, start=1):
        print(f"{index}. {name}")

    print("0. Cancel")

    try:
        choice = int(input("Select report: "))

        if choice == 0:
            return None

        if 1 <= choice <= len(report_names):
            return report_names[choice - 1]

    except ValueError:
        pass

    print("Invalid selection.")
    return None


def timestamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def safe_cell(value):
    if isinstance(value, str):
        if value.startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + value

    return value


def preview_report():
    report_name = select_report()

    if not report_name:
        return

    headers, records = get_report(report_name)

    print(f"\n{report_name.upper()} REPORT")
    print("Report date:", date.today().isoformat())

    print_table(headers, records)


def export_csv():
    report_name = select_report()

    if not report_name:
        return

    headers, records = get_report(report_name)

    filename = (
        report_name.lower().replace(" ", "_")
        + "_"
        + timestamp()
        + ".csv"
    )

    file_path = REPORT_DIR / filename

    try:
        with open(
            file_path,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            writer = csv.writer(file, delimiter=";")

            writer.writerow(headers)

            writer.writerows(
                [safe_cell(value) for value in row]
                for row in records
            )

        print("\nCSV report exported successfully.")
        print("Total records:", len(records))
        print("File:", file_path)

    except OSError as error:
        print("Export failed:", error)


def create_excel(report_names, filename):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import (
            Font,
            PatternFill,
            Alignment,
            Border,
            Side
        )
        from openpyxl.utils import get_column_letter

    except ImportError:
        print("\nOpenpyxl is not installed.")
        print("Run this command in PyCharm Terminal:")
        print("python -m pip install openpyxl")
        return

    workbook = Workbook()
    workbook.remove(workbook.active)

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="17365D"
    )

    alternate_fill = PatternFill(
        fill_type="solid",
        fgColor="EDF3F8"
    )

    red_fill = PatternFill(
        fill_type="solid",
        fgColor="FFC7CE"
    )

    orange_fill = PatternFill(
        fill_type="solid",
        fgColor="FCE4D6"
    )

    yellow_fill = PatternFill(
        fill_type="solid",
        fgColor="FFF2CC"
    )

    green_fill = PatternFill(
        fill_type="solid",
        fgColor="E2F0D9"
    )

    bottom_border = Border(
        bottom=Side(
            style="thin",
            color="D9E2F3"
        )
    )

    total_records = 0

    for report_name in report_names:
        headers, records = get_report(report_name)

        sheet = workbook.create_sheet(
            title=report_name
        )

        sheet.append(headers)

        for row in records:
            sheet.append([
                safe_cell(value)
                for value in row
            ])

        total_records += len(records)

        for cell in sheet[1]:
            cell.font = Font(
                bold=True,
                color="FFFFFF",
                size=11
            )

            cell.fill = header_fill

            cell.alignment = Alignment(
                horizontal="center",
                vertical="center"
            )

        sheet.row_dimensions[1].height = 28

        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.border = bottom_border

                cell.alignment = Alignment(
                    vertical="center"
                )

                if cell.row % 2 == 0:
                    cell.fill = alternate_fill

                if cell.value == "EXPIRED":
                    cell.fill = red_fill

                elif cell.value == "CRITICAL":
                    cell.fill = orange_fill

                elif cell.value == "WARNING":
                    cell.fill = yellow_fill

                elif cell.value in (
                    "VALID",
                    "Available",
                    "Completed"
                ):
                    cell.fill = green_fill

        for column in sheet.columns:
            max_length = 0

            for cell in column:
                if cell.value is not None:
                    max_length = max(
                        max_length,
                        len(str(cell.value))
                    )

            column_letter = get_column_letter(
                column[0].column
            )

            sheet.column_dimensions[
                column_letter
            ].width = min(
                max(max_length + 4, 15),
                60
            )

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        sheet.sheet_view.showGridLines = False

    file_path = REPORT_DIR / filename

    try:
        workbook.save(file_path)

        print("\nExcel report exported successfully.")
        print("Worksheets:", len(report_names))
        print("Total records:", total_records)
        print("File:", file_path)

    except OSError as error:
        print("Export failed:", error)

    finally:
        workbook.close()


def export_excel():
    report_name = select_report()

    if not report_name:
        return

    filename = (
        report_name.lower().replace(" ", "_")
        + "_"
        + timestamp()
        + ".xlsx"
    )

    create_excel(
        [report_name],
        filename
    )


def export_all_excel():
    filename = (
        "maritime_crew_management_"
        + timestamp()
        + ".xlsx"
    )

    create_excel(
        list(QUERIES.keys()),
        filename
    )


def list_saved_reports():
    files = sorted(
        [
            file for file in REPORT_DIR.iterdir()
            if file.is_file()
            and file.suffix.lower() in (".csv", ".xlsx")
        ],
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )

    if not files:
        print("No saved reports found.")
        return

    records = []

    for file in files:
        modified = datetime.fromtimestamp(
            file.stat().st_mtime
        ).strftime("%Y-%m-%d %H:%M:%S")

        size = round(
            file.stat().st_size / 1024,
            2
        )

        records.append((
            file.name,
            modified,
            f"{size} KB"
        ))

    print("\nSAVED REPORTS")
    print("Folder:", REPORT_DIR)

    print_table(
        ["File Name", "Created / Modified", "Size"],
        records
    )


def open_report_folder():
    import os
    import platform
    import subprocess

    try:
        system = platform.system()

        if system == "Windows":
            os.startfile(str(REPORT_DIR))

        elif system == "Darwin":
            subprocess.Popen([
                "open",
                str(REPORT_DIR)
            ])

        else:
            subprocess.Popen([
                "xdg-open",
                str(REPORT_DIR)
            ])

    except OSError as error:
        print("Cannot open report folder:", error)


def main():
    while True:
        print("\nREPORT MANAGEMENT SYSTEM")
        print("=" * 45)
        print("1. Preview Report")
        print("2. Export Report to CSV")
        print("3. Export Report to Excel")
        print("4. Export All Reports to Excel")
        print("5. List Saved Reports")
        print("6. Open Reports Folder")
        print("7. Exit")

        choice = input("Select option: ").strip()

        try:
            if choice == "1":
                preview_report()

            elif choice == "2":
                export_csv()

            elif choice == "3":
                export_excel()

            elif choice == "4":
                export_all_excel()

            elif choice == "5":
                list_saved_reports()

            elif choice == "6":
                open_report_folder()

            elif choice == "7":
                break

            else:
                print("Invalid option.")

        except sqlite3.Error as error:
            print("Database error:", error)


if __name__ == "__main__":
    try:
        main()
    finally:
        conn.close()