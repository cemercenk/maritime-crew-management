# Maritime Crew Management System

A Python and SQLite desktop application for maritime personnel administration and fleet operations. Designed as a portfolio project to demonstrate the integration of maritime operational workflows, database management, reporting, and graphical user interfaces.

## Application Screenshot

The dashboard displays personnel availability, active vessels, onboard crew, planned crew changes and certificate alerts.

![Maritime Crew Management System dashboard](docs/dashboard.png)

## Features

- **Dashboard:** Fleet overview, personnel availability, POB and certificate alerts.
- **Crew Management:** Register, search, update and manage personnel records.
- **Vessel Management:** Manage vessel details and crew capacity.
- **Certificate Management:** Track certificate validity and expiry alerts.
- **Crew Assignments:** Manage sign-on, sign-off and assignment history, with capacity and duplicate assignment checks.
- **Crew Changes:** Plan, update, complete and cancel personnel movements.
- **Persons on Board (POB):** View onboard crew manifests, occupancy and capacity alerts.
- **Reporting:** Export individual reports to CSV or Excel, or generate a consolidated Excel workbook with eight worksheets.
- **Graphical Interface:** Tkinter-based navigation, tables, record selection and data-entry dialogs.

## Technology Stack

- Python 3
- SQLite
- Tkinter / ttk
- openpyxl
- PyCharm
- Git and GitHub

## Getting Started

Clone this repository using the URL available from its **Code** button, then open the project directory in PyCharm.

Install the Excel reporting dependency:

```bash
python -m pip install openpyxl
```

Run the graphical application from the project root:

```bash
python src/gui.py
```

Alternatively, right-click `src/gui.py` in PyCharm and select **Run 'gui'**.

The application uses a local `crew.db` SQLite database. The management modules initialize their respective tables when imported. No existing personnel database is required to start a fresh installation.

## Project Structure

```text
maritime-crew-management/
├── src/
│   ├── main.py
│   ├── crew.py
│   ├── vessel.py
│   ├── certificate.py
│   ├── assignment.py
│   ├── crew_change.py
│   ├── pob.py
│   ├── reports.py
│   └── gui.py
├── docs/
│   └── dashboard.png
├── .gitignore
└── README.md
```

## Certificate Monitoring

| Status | Remaining validity |
|---|---|
| VALID | More than 90 days |
| WARNING | 31–90 days |
| CRITICAL | 0–30 days |
| EXPIRED | Past expiry date |

## Data Privacy

The local database, exported reports, virtual environments and IDE configuration are excluded from version control. Use fictional personnel and vessel records for public demonstrations. Do not publish passport numbers, real crew records or confidential operational information.

## Project Status

Functional portfolio prototype. Core workflows and Excel reporting have been manually exercised during development; comprehensive automated testing and full GUI integration testing remain future work. POB currently represents registered crew with active assignments, not all passengers or visitors. The application is not a certified maritime compliance or safety-critical system.

## Future Improvements

- Role-based access and audit logs
- Automated integration tests
- Certificate requirements by position
- Advanced rotation and travel planning
- Visitor and passenger tracking

## Author

**Cem Ercenk Kurt**

Maritime operations, personnel management and software development portfolio project.
