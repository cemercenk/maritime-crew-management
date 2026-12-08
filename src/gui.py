import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
from datetime import date
import sqlite3
import calendar
import re
import tkinter.font as tkfont

import crew
import vessel
import certificate
import assignment
import crew_change
import pob
import reports


DB_PATH = Path(__file__).resolve().parent.parent / "crew.db"

NAVY = "#142B45"
BLUE = "#245B86"
WHITE = "#FFFFFF"
BACKGROUND = "#F0F4F8"
TEXT = "#20354B"
GREEN = "#16836B"


class OperationCancelled(Exception):
    pass


class MaritimeApp:

    def __init__(self, root):
        self.root = root
        self.root.title("Maritime Crew Management System")
        self.root.geometry("1450x850")
        self.root.minsize(1000, 650)
        self.root.configure(bg=BACKGROUND)

        self.current_page = "Dashboard"
        self.table = None
        self.action_buttons = {}
        self.headers = []

        self.configure_styles()
        self.create_layout()
        self.show_dashboard()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close_application
        )

    def configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Treeview",
            background=WHITE,
            foreground=TEXT,
            fieldbackground=WHITE,
            rowheight=32,
            font=("Segoe UI", 10)
        )

        style.configure(
            "Treeview.Heading",
            background=NAVY,
            foreground=WHITE,
            font=("Segoe UI", 10, "bold"),
            padding=8
        )

        style.map(
            "Treeview",
            background=[("selected", BLUE)],
            foreground=[("selected", WHITE)]
        )

        style.configure(
            "TButton",
            font=("Segoe UI", 10),
            padding=8
        )

    def create_layout(self):
        header = tk.Frame(
            self.root,
            bg=NAVY,
            height=80
        )

        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="MARITIME CREW MANAGEMENT SYSTEM",
            bg=NAVY,
            fg=WHITE,
            font=("Segoe UI", 22, "bold")
        ).pack(side="left", padx=25)

        tk.Label(
            header,
            text=date.today().isoformat(),
            bg=NAVY,
            fg=WHITE,
            font=("Segoe UI", 12)
        ).pack(side="right", padx=25)

        body = tk.Frame(
            self.root,
            bg=BACKGROUND
        )

        body.pack(fill="both", expand=True)

        sidebar = tk.Frame(
            body,
            bg=NAVY,
            width=230
        )

        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        self.content = tk.Frame(
            body,
            bg=BACKGROUND,
            padx=22,
            pady=18
        )

        self.content.pack(
            side="right",
            fill="both",
            expand=True
        )

        navigation = [
            ("Dashboard", self.show_dashboard),
            ("Crew Management", self.show_crew),
            ("Vessel Management", self.show_vessels),
            ("Certificates", self.show_certificates),
            ("Crew Assignments", self.show_assignments),
            ("Crew Changes", self.show_crew_changes),
            ("Persons on Board", self.show_pob),
            ("Reports and Excel", self.show_reports)
        ]

        for title, command in navigation:
            button = tk.Button(
                sidebar,
                text=title,
                command=command,
                bg=NAVY,
                fg=WHITE,
                activebackground=BLUE,
                activeforeground=WHITE,
                font=("Segoe UI", 11),
                relief="flat",
                anchor="w",
                padx=20,
                pady=15,
                cursor="hand2"
            )

            button.pack(fill="x")

            button.bind(
                "<Enter>",
                lambda event, b=button: b.configure(bg=BLUE)
            )

            button.bind(
                "<Leave>",
                lambda event, b=button: b.configure(bg=NAVY)
            )

        tk.Button(
            sidebar,
            text="Exit Application",
            command=self.close_application,
            bg="#A33D42",
            fg=WHITE,
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            pady=12
        ).pack(
            side="bottom",
            fill="x",
            padx=12,
            pady=15
        )

        self.status_var = tk.StringVar(
            value="System ready"
        )

        status_bar = tk.Label(
            self.root,
            textvariable=self.status_var,
            anchor="w",
            bg="#DCE5ED",
            fg=TEXT,
            padx=15,
            pady=7,
            font=("Segoe UI", 10)
        )

        status_bar.pack(fill="x", side="bottom")

    def query(self, sql, parameters=()):
        if not DB_PATH.is_file():
            raise FileNotFoundError(f"Database not found: {DB_PATH}")
        connection = sqlite3.connect(DB_PATH)

        try:
            return connection.execute(
                sql,
                parameters
            ).fetchall()

        finally:
            connection.close()

    def scalar(self, sql):
        return self.query(sql)[0][0]

    def clear_content(self):
        self.table = None
        self.action_buttons = {}

        for widget in self.content.winfo_children():
            widget.destroy()

    def page_title(self, title, subtitle=""):
        self.clear_content()
        self.current_page = title

        tk.Label(
            self.content,
            text=title,
            bg=BACKGROUND,
            fg=NAVY,
            font=("Segoe UI", 25, "bold")
        ).pack(anchor="w")

        tk.Label(
            self.content,
            text=subtitle,
            bg=BACKGROUND,
            fg="#62758A",
            font=("Segoe UI", 11)
        ).pack(anchor="w", pady=(3, 18))

        self.status_var.set(title)

    def create_table(self, headers, records):
        frame = tk.Frame(
            self.content,
            bg=WHITE
        )

        frame.pack(
            fill="both",
            expand=True,
            pady=10
        )

        self.headers = list(headers)
        records = list(records)
        columns = [
            f"column_{i}"
            for i in range(len(headers))
        ]

        self.table = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )

        vertical = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=self.table.yview
        )

        horizontal = ttk.Scrollbar(
            frame,
            orient="horizontal",
            command=self.table.xview
        )

        self.table.configure(
            yscrollcommand=vertical.set,
            xscrollcommand=horizontal.set
        )

        self.table.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        vertical.grid(
            row=0,
            column=1,
            sticky="ns"
        )

        horizontal.grid(
            row=1,
            column=0,
            sticky="ew"
        )

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        for index, header in enumerate(headers):
            column = columns[index]

            self.table.heading(
                column,
                text=header
            )

            vals = [r[index] for r in records if r[index] not in (None, "")]
            numeric = bool(vals) and all(isinstance(v, (int, float)) for v in vals)
            anchor = "e" if numeric else "w"
            font = tkfont.Font(font=("Segoe UI", 10))
            width = max([font.measure(str(header)) + 32] + [font.measure(str(v)) + 24 for v in vals])
            self.table.heading(column, anchor=anchor)
            self.table.column(column, width=max(80, width), minwidth=80, anchor=anchor, stretch=False)

        self.table.tag_configure(
            "even",
            background="#EDF3F8"
        )

        self.table.tag_configure(
            "odd",
            background=WHITE
        )

        for index, record in enumerate(records):
            values = [
                "" if value is None else value
                for value in record
            ]

            self.table.insert(
                "",
                "end",
                values=values,
                tags=(
                    "even" if index % 2 == 0 else "odd",
                )
            )

        self.table.bind("<<TreeviewSelect>>", self.update_actions)
        self.update_actions()

        tk.Label(
            self.content,
            text=f"Total records: {len(records)}",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")

    def selected_id(self):
        if self.table is None:
            return None

        selection = self.table.selection()

        if not selection:
            messagebox.showwarning(
                "Selection Required",
                "Please select a record first."
            )

            return None

        values = self.table.item(
            selection[0],
            "values"
        )

        return str(values[0])

    def toolbar(self, actions):
        bar = tk.Frame(
            self.content,
            bg=BACKGROUND
        )

        bar.pack(fill="x", pady=(0, 5))

        for title, command in actions:
            button = ttk.Button(bar, text=title, command=command)
            button.pack(side="left", padx=(0, 6))
            self.action_buttons[title] = button
        self.update_actions()

    def update_actions(self, event=None):
        row = self.table.selection() if self.table else ()
        values = self.table.item(row[0], "values") if row else ()
        status = next((str(v).strip().lower() for h,v in zip(self.headers, values)
                       if "status" in str(h).lower()), "")
        for title, button in self.action_buttons.items():
            if "Selected" not in title:
                continue
            enabled = bool(row)
            if title == "Sign Off Selected":
                enabled = enabled and status == "active"
            if title in ("Complete Selected", "Cancel Selected") or (title == "Edit Selected" and self.current_page == "Crew Changes"):
                enabled = enabled and status == "planned"
            button.configure(state="normal" if enabled else "disabled")

    def calendar_picker(self, parent, variable):
        try:
            chosen = date.fromisoformat(variable.get())
        except ValueError:
            chosen = date.today()
        win = tk.Toplevel(parent)
        win.title("Select Date")
        win.transient(parent)
        year, month = chosen.year, chosen.month
        def draw():
            for child in win.winfo_children():
                child.destroy()
            ttk.Button(win, text="<", command=lambda: move(-1)).grid(row=0,column=0)
            ttk.Label(win, text=f"{calendar.month_name[month]} {year}").grid(row=0,column=1,columnspan=5)
            ttk.Button(win, text=">", command=lambda: move(1)).grid(row=0,column=6)
            for i, day in enumerate(calendar.day_abbr):
                ttk.Label(win,text=day).grid(row=1,column=i)
            for r, week in enumerate(calendar.monthcalendar(year,month),2):
                for c, day in enumerate(week):
                    if day:
                        ttk.Button(win,text=str(day),width=4,command=lambda d=day: select(d)).grid(row=r,column=c)
        def move(delta):
            nonlocal year, month
            year, m = divmod(year*12+month-1+delta,12)
            month=m+1
            draw()
        def select(day):
            variable.set(date(year,month,day).isoformat())
            win.destroy()
        draw()
        win.grab_set()
        parent.wait_window(win)
        if parent.winfo_exists():
            parent.grab_set()

    def date_input(self, prompt):
        win = tk.Toplevel(self.root)
        win.title("Date")
        win.transient(self.root)
        ttk.Label(win,text=prompt,wraplength=500).pack(padx=12,pady=10)
        var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(win,textvariable=var).pack(padx=12)
        ttk.Button(win,text="Calendar",command=lambda:self.calendar_picker(win,var)).pack(pady=4)
        result = []
        def save():
            try:
                result.append(date.fromisoformat(var.get().strip() or date.today().isoformat()).isoformat())
            except ValueError:
                messagebox.showerror("Invalid Date","Use YYYY-MM-DD",parent=win)
                return
            win.destroy()
        ttk.Button(win,text="OK",command=save).pack(pady=5)
        ttk.Button(win,text="Cancel",command=win.destroy).pack(pady=5)
        win.bind("<Return>",lambda e:save())
        win.grab_set()
        self.root.wait_window(win)
        if not result:
            raise OperationCancelled
        return result[0]

    def edit_record(self, table, refresh):
        record_id = self.selected_id()
        if record_id is None:
            return
        # Read actual database schema; do not infer columns from report aliases.
        try:
            schema = self.query(f'PRAGMA table_info("{table}")')
            keys = [c[1] for c in schema if c[5]]
            if len(keys) != 1:
                raise ValueError("Expected a single primary key")
            key = keys[0]
            quote = lambda n: '"' + n.replace('"','""') + '"'
            cols = [c[1] for c in schema]
            rows = self.query(f'SELECT * FROM "{table}" WHERE {quote(key)}=?', (record_id,))
            if not rows:
                raise ValueError("Record not found")
        except Exception as e:
            messagebox.showerror("Edit Error",str(e),parent=self.root)
            return
        win = tk.Toplevel(self.root)
        win.title(f"Edit {table} — ID {record_id}")
        win.transient(self.root)
        fields = {}
        # Foreign keys, IDs and workflow state are protected from direct edits.
        protected = {key, "status"} | {r[3] for r in self.query(f'PRAGMA foreign_key_list("{table}")')}
        for i,(col,val) in enumerate(zip(cols,rows[0])):
            ttk.Label(win,text=col.replace("_"," ").title()).grid(row=i,column=0,sticky="w",padx=10,pady=4)
            var = tk.StringVar(value="" if val is None else str(val))
            entry=ttk.Entry(win,textvariable=var,width=38)
            entry.grid(row=i,column=1,padx=10,pady=4)
            if col in protected or col.endswith("_id"):
                entry.configure(state="readonly")
            else:
                fields[col]=(var,val)
                if "date" in col.lower() or col.lower().endswith("_on"):
                    ttk.Button(win,text="Calendar",command=lambda v=var:self.calendar_picker(win,v)).grid(row=i,column=2,padx=5)
        def save():
            changes={}
            try:
                for col,(var,old) in fields.items():
                    value=var.get().strip()
                    if value == ("" if old is None else str(old)):
                        continue
                    if value and ("date" in col.lower() or col.lower().endswith("_on")):
                        value=date.fromisoformat(value).isoformat()
                    changes[col]=value
                if changes:
                    with sqlite3.connect(DB_PATH) as conn:
                        conn.execute("PRAGMA foreign_keys=ON")
                        cursor=conn.execute(f'UPDATE "{table}" SET '+", ".join(quote(c)+"=?" for c in changes)+f' WHERE {quote(key)}=?', (*changes.values(),record_id))
                        if cursor.rowcount != 1:
                            raise ValueError("Record not updated")
            except Exception as e:
                messagebox.showerror("Save Error",str(e),parent=win)
                return
            win.destroy()
            refresh()
        ttk.Button(win,text="Save",command=save).grid(row=len(cols),column=1,pady=12)
        ttk.Button(win,text="Cancel",command=win.destroy).grid(row=len(cols),column=2,pady=12)
        win.grab_set()

    def show_output(self, title, output):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.geometry("1000x500")
        window.transient(self.root)

        frame = tk.Frame(window)
        frame.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        text = tk.Text(
            frame,
            font=("Consolas", 10),
            wrap="none"
        )

        vertical = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=text.yview
        )

        horizontal = ttk.Scrollbar(
            frame,
            orient="horizontal",
            command=text.xview
        )

        text.configure(
            yscrollcommand=vertical.set,
            xscrollcommand=horizontal.set
        )

        text.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        text.insert("1.0", output)
        text.configure(state="disabled")

        ttk.Button(
            window,
            text="Close",
            command=window.destroy
        ).pack(pady=10)

    def run_operation(
        self,
        function,
        refresh=None,
        preset=None,
        confirmed_delete=False
    ):
        output = StringIO()
        supplied = iter(preset or [])

        def graphical_input(prompt=""):
            try:
                value = next(supplied)

            except StopIteration:
                context = output.getvalue()

                if len(context) > 1500:
                    context = context[-1500:]

                if confirmed_delete:
                    if re.search(r"(?:y\s*/\s*n|yes\s*/\s*no|confirm|are you sure)", prompt, re.I):
                        value = "y"
                    else:
                        raise OperationCancelled
                elif re.search(r"date|yyyy-mm-dd", prompt, re.I):
                    value = self.date_input(prompt)
                elif re.search(r"y\s*/\s*n|yes\s*/\s*no", prompt, re.I):
                    value = "y" if messagebox.askyesno("Confirm",prompt,parent=self.root) else "n"
                else:
                    value = simpledialog.askstring(
                        "Maritime Crew Management", context + "\n" + prompt, parent=self.root
                    )

                if value is None:
                    raise OperationCancelled

            print(prompt + str(value))

            return str(value)

        try:
            with redirect_stdout(output):
                with patch(
                    "builtins.input",
                    graphical_input
                ):
                    function()

            result = output.getvalue().strip()

            if refresh:
                refresh()

            if result and not confirmed_delete:
                self.show_output(
                    "Operation Result",
                    result
                )

            self.status_var.set(
                "Operation finished"
            )

        except OperationCancelled:
            self.status_var.set(
                "Operation cancelled"
            )

        except Exception as error:
            messagebox.showerror(
                "Operation Error",
                str(error)
            )

    def record_operation(self, function, refresh):
        record_id = self.selected_id()

        if record_id is None:
            return

        deleting = function.__name__.startswith("delete_")
        if deleting:
            values = self.table.item(self.table.selection()[0], "values")
            names = [str(v) for h,v in zip(self.headers,values) if "name" in str(h).lower() or "title" in str(h).lower()]
            name = " ".join(names) or (str(values[1]) if len(values)>1 else "")
            if not messagebox.askyesno("Delete Selected", f"ID: {record_id}\n{name}\n\nDelete this record?",parent=self.root):
                return
        self.run_operation(function, refresh, preset=[record_id], confirmed_delete=deleting)

    def show_dashboard(self):
        self.page_title(
            "Dashboard",
            "Maritime personnel and fleet overview"
        )

        metrics = [
            (
                "Registered Crew",
                self.scalar("SELECT COUNT(*) FROM crew")
            ),
            (
                "Available Crew",
                self.scalar(
                    "SELECT COUNT(*) FROM crew "
                    "WHERE status = 'Available'"
                )
            ),
            (
                "Active Vessels",
                self.scalar(
                    "SELECT COUNT(*) FROM vessels "
                    "WHERE status = 'Active'"
                )
            ),
            (
                "Persons on Board",
                self.scalar(
                    "SELECT COUNT(*) FROM assignments "
                    "WHERE status = 'Active'"
                )
            ),
            (
                "Planned Crew Changes",
                self.scalar(
                    "SELECT COUNT(*) FROM crew_changes "
                    "WHERE status = 'Planned'"
                )
            ),
            (
                "Certificate Alerts",
                self.scalar(
                    "SELECT COUNT(*) FROM certificates "
                    "WHERE expiry_date <= "
                    "date('now','localtime','+90 days')"
                )
            )
        ]

        cards = tk.Frame(
            self.content,
            bg=BACKGROUND
        )

        cards.pack(fill="x", pady=5)

        for index, (title, value) in enumerate(metrics):
            row = index // 3
            column = index % 3

            card = tk.Frame(
                cards,
                bg=WHITE,
                padx=20,
                pady=15
            )

            card.grid(
                row=row,
                column=column,
                sticky="nsew",
                padx=6,
                pady=6
            )

            cards.columnconfigure(column, weight=1)

            tk.Label(
                card,
                text=title,
                bg=WHITE,
                fg=TEXT,
                font=("Segoe UI", 11)
            ).pack(anchor="w")

            tk.Label(
                card,
                text=str(value),
                bg=WHITE,
                fg=GREEN,
                font=("Segoe UI", 30, "bold")
            ).pack(anchor="w")

        tk.Label(
            self.content,
            text="Fleet Overview",
            bg=BACKGROUND,
            fg=NAVY,
            font=("Segoe UI", 16, "bold")
        ).pack(anchor="w", pady=(20, 0))

        headers, records = reports.get_report(
            "Fleet POB"
        )

        self.create_table(headers, records)

    def show_crew(self):
        self.page_title(
            "Crew Management",
            "Personnel registration and administration"
        )

        self.toolbar([
            (
                "Add Crew",
                lambda: self.run_operation(
                    crew.add_crew,
                    self.show_crew
                )
            ),
            (
                "Edit Selected",
                lambda: self.edit_record(
                    "crew",
                    self.show_crew
                )
            ),
            (
                "Delete Selected",
                lambda: self.record_operation(
                    crew.delete_crew,
                    self.show_crew
                )
            ),
            (
                "Search",
                lambda: self.run_operation(
                    crew.search_crew
                )
            ),
            ("Refresh", self.show_crew)
        ])

        headers, records = reports.get_report(
            "Crew"
        )

        self.create_table(headers, records)

    def show_vessels(self):
        self.page_title(
            "Vessel Management",
            "Fleet registration and vessel information"
        )

        self.toolbar([
            (
                "Add Vessel",
                lambda: self.run_operation(
                    vessel.add_vessel,
                    self.show_vessels
                )
            ),
            (
                "Edit Selected",
                lambda: self.edit_record(
                    "vessels",
                    self.show_vessels
                )
            ),
            (
                "Delete Selected",
                lambda: self.record_operation(
                    vessel.delete_vessel,
                    self.show_vessels
                )
            ),
            (
                "Search",
                lambda: self.run_operation(
                    vessel.search_vessel
                )
            ),
            ("Refresh", self.show_vessels)
        ])

        headers, records = reports.get_report(
            "Vessels"
        )

        self.create_table(headers, records)

    def show_certificates(self):
        self.page_title(
            "Certificates",
            "Certificate validity and expiry monitoring"
        )

        self.toolbar([
            (
                "Add Certificate",
                lambda: self.run_operation(
                    certificate.add_certificate,
                    self.show_certificates
                )
            ),
            (
                "Edit Selected",
                lambda: self.edit_record(
                    "certificates",
                    self.show_certificates
                )
            ),
            (
                "Delete Selected",
                lambda: self.record_operation(
                    certificate.delete_certificate,
                    self.show_certificates
                )
            ),
            (
                "Expiry Alerts",
                lambda: self.run_operation(
                    lambda: certificate.list_certificates(
                        alerts_only=True
                    )
                )
            ),
            (
                "Search",
                lambda: self.run_operation(
                    certificate.search_certificate
                )
            ),
            ("Refresh", self.show_certificates)
        ])

        headers, records = reports.get_report(
            "Certificates"
        )

        self.create_table(headers, records)

    def show_assignments(self):
        self.page_title(
            "Crew Assignments",
            "Personnel assignment and sign-on / sign-off"
        )

        self.toolbar([
            (
                "Assign Crew",
                lambda: self.run_operation(
                    assignment.assign_crew,
                    self.show_assignments
                )
            ),
            (
                "Sign Off Selected",
                lambda: self.record_operation(
                    assignment.sign_off_crew,
                    self.show_assignments
                )
            ),
            (
                "Active Assignments",
                lambda: self.run_operation(
                    lambda: assignment.list_assignments(
                        active_only=True
                    )
                )
            ),
            (
                "Vessel Crew List",
                lambda: self.run_operation(
                    assignment.vessel_crew_list
                )
            ),
            (
                "Crew History",
                lambda: self.run_operation(
                    assignment.crew_history
                )
            ),
            ("Refresh", self.show_assignments)
        ])

        headers, records = reports.get_report(
            "Assignments"
        )

        self.create_table(headers, records)

    def show_crew_changes(self):
        self.page_title(
            "Crew Changes",
            "Crew rotation planning and execution"
        )

        self.toolbar([
            (
                "Plan Change",
                lambda: self.run_operation(
                    crew_change.plan_crew_change,
                    self.show_crew_changes
                )
            ),
            (
                "Edit Selected",
                lambda: self.edit_record(
                    "crew_changes",
                    self.show_crew_changes
                )
            ),
            (
                "Complete Selected",
                lambda: self.record_operation(
                    crew_change.complete_crew_change,
                    self.show_crew_changes
                )
            ),
            (
                "Cancel Selected",
                lambda: self.record_operation(
                    crew_change.cancel_crew_change,
                    self.show_crew_changes
                )
            ),
            (
                "Upcoming",
                lambda: self.run_operation(
                    lambda: crew_change.list_changes(
                        status="Planned",
                        upcoming=True
                    )
                )
            ),
            (
                "Overdue",
                lambda: self.run_operation(
                    crew_change.overdue_changes
                )
            ),
            ("Refresh", self.show_crew_changes)
        ])

        headers, records = reports.get_report(
            "Crew Changes"
        )

        self.create_table(headers, records)

    def show_pob(self):
        self.page_title(
            "Persons on Board",
            "Fleet occupancy and onboard personnel"
        )

        self.toolbar([
            (
                "Vessel Manifest",
                lambda: self.run_operation(
                    pob.vessel_pob
                )
            ),
            (
                "All Onboard",
                lambda: self.run_operation(
                    pob.all_personnel_onboard
                )
            ),
            (
                "Capacity Alerts",
                lambda: self.run_operation(
                    pob.capacity_alerts
                )
            ),
            (
                "Find Personnel",
                lambda: self.run_operation(
                    pob.find_personnel
                )
            ),
            (
                "Nationality Summary",
                lambda: self.run_operation(
                    pob.nationality_summary
                )
            ),
            ("Refresh", self.show_pob)
        ])

        headers, records = reports.get_report(
            "Fleet POB"
        )

        self.create_table(headers, records)

    def show_reports(self):
        self.page_title(
            "Reports and Excel",
            "Preview and export maritime management reports"
        )

        self.toolbar([
            (
                "Export All to Excel",
                lambda: self.run_operation(
                    reports.export_all_excel
                )
            ),
            (
                "Export Selected Report",
                lambda: self.run_operation(
                    reports.export_excel
                )
            ),
            (
                "Export CSV",
                lambda: self.run_operation(
                    reports.export_csv
                )
            ),
            (
                "Saved Reports",
                lambda: self.run_operation(
                    reports.list_saved_reports
                )
            ),
            (
                "Open Reports Folder",
                reports.open_report_folder
            )
        ])

        selection_frame = tk.Frame(
            self.content,
            bg=BACKGROUND
        )

        selection_frame.pack(
            fill="x",
            pady=10
        )

        tk.Label(
            selection_frame,
            text="Select Report:",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 11)
        ).pack(side="left", padx=(0, 10))

        selected_report = tk.StringVar(
            value="Crew"
        )

        combo = ttk.Combobox(
            selection_frame,
            textvariable=selected_report,
            values=list(reports.QUERIES.keys()),
            state="readonly",
            width=30
        )

        combo.pack(side="left")

        def preview():
            report_name = selected_report.get()

            headers, records = reports.get_report(
                report_name
            )

            output = StringIO()

            with redirect_stdout(output):
                reports.print_table(
                    headers,
                    records
                )

            self.show_output(
                report_name + " Report",
                output.getvalue()
            )

        ttk.Button(
            selection_frame,
            text="Preview",
            command=preview
        ).pack(side="left", padx=10)

        records = [
            (index, name)
            for index, name in enumerate(
                reports.QUERIES.keys(),
                start=1
            )
        ]

        self.create_table(
            ["Report ID", "Report Name"],
            records
        )

    def close_application(self):
        if not messagebox.askyesno(
            "Exit",
            "Close Maritime Crew Management System?"
        ):
            return

        modules = [
            crew,
            vessel,
            certificate,
            assignment,
            crew_change,
            pob,
            reports
        ]

        for module in modules:
            try:
                module.conn.close()

            except Exception:
                pass

        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = MaritimeApp(root)
    root.mainloop()
