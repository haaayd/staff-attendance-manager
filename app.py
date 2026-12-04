"""
Staff Attendance & Time-Off Manager - frontend (Tkinter).

Run:   python app.py
Build: create_exe.bat   (Windows)

Tabs:
    Requests        - add / edit time off, approve or deny
    Daily Staffing  - who is out on a date, and a 14-day availability outlook
    Employees       - staff list, add employees, mark active/inactive
    Activity Log    - every action taken in the app, with timestamps
"""
import tkinter as tk
from datetime import date, timedelta
from tkinter import messagebox, ttk

import database as db

MIN_STAFF = 15          # highlight days where fewer people than this are available
OUTLOOK_DAYS = 14

STATUS_COLORS = {"Pending": "#fff3cd", "Approved": "#d4edda", "Denied": "#f8d7da"}


def make_tree(parent, columns):
    """Treeview with a vertical scrollbar. columns = [(key, heading, width), ...]"""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                        selectmode="browse")
    for key, heading, width in columns:
        tree.heading(key, text=heading)
        tree.column(key, width=width, anchor="w", stretch=key in ("notes", "details"))
    sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    for status, color in STATUS_COLORS.items():
        tree.tag_configure(status, background=color)
    tree.tag_configure("low", background="#f8d7da")
    return frame, tree


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Staff Attendance & Time-Off Manager")
        self.geometry("1150x680")
        self.minsize(950, 560)

        db.init_db()

        self.emp_lookup = {}     # "Last, First (#id)" -> employee_id
        self.type_lookup = {}    # "Vacation" -> absence_type_id
        self.selected_request = None

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)
        tabs = {}
        for name in ("Requests", "Daily Staffing", "Employees", "Activity Log"):
            tabs[name] = ttk.Frame(self.nb, padding=8)
            self.nb.add(tabs[name], text=name)

        self.build_requests_tab(tabs["Requests"])
        self.build_staffing_tab(tabs["Daily Staffing"])
        self.build_employees_tab(tabs["Employees"])
        self.build_log_tab(tabs["Activity Log"])

        self.status_bar = ttk.Label(self, text=f"Database: {db.DB_PATH}", anchor="w")
        self.status_bar.pack(fill="x", padx=8, pady=(0, 6))

        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh_all())
        self.refresh_all()

    # ------------------------------------------------------------------
    # Shared
    # ------------------------------------------------------------------
    def refresh_all(self):
        self.load_lookups()
        self.refresh_requests()
        self.refresh_staffing()
        self.refresh_employees()
        self.refresh_log()

    def load_lookups(self):
        self.emp_lookup = {
            f"{e['last_name']}, {e['first_name']} (#{e['employee_id']})": e["employee_id"]
            for e in db.list_employees(active_only=True)
        }
        self.type_lookup = {t["name"]: t["absence_type_id"] for t in db.list_absence_types()}
        self.emp_combo["values"] = list(self.emp_lookup)
        self.type_combo["values"] = list(self.type_lookup)

    def flash(self, msg):
        self.status_bar.config(text=msg)

    # ------------------------------------------------------------------
    # Requests tab
    # ------------------------------------------------------------------
    def build_requests_tab(self, tab):
        form = ttk.LabelFrame(tab, text="Request details", padding=10)
        form.pack(side="left", fill="y", padx=(0, 10))

        self.emp_var = tk.StringVar()
        self.type_var = tk.StringVar()
        self.start_var = tk.StringVar(value=date.today().isoformat())
        self.end_var = tk.StringVar(value=date.today().isoformat())
        self.notes_var = tk.StringVar()

        ttk.Label(form, text="Employee").grid(row=0, column=0, sticky="w")
        self.emp_combo = ttk.Combobox(form, textvariable=self.emp_var, state="readonly",
                                      width=28)
        self.emp_combo.grid(row=1, column=0, sticky="we", pady=(0, 8))

        ttk.Label(form, text="Absence type").grid(row=2, column=0, sticky="w")
        self.type_combo = ttk.Combobox(form, textvariable=self.type_var, state="readonly",
                                       width=28)
        self.type_combo.grid(row=3, column=0, sticky="we", pady=(0, 8))

        ttk.Label(form, text="Start date (YYYY-MM-DD)").grid(row=4, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.start_var).grid(row=5, column=0, sticky="we",
                                                          pady=(0, 8))
        ttk.Label(form, text="End date (YYYY-MM-DD)").grid(row=6, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.end_var).grid(row=7, column=0, sticky="we",
                                                        pady=(0, 8))
        ttk.Label(form, text="Notes").grid(row=8, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.notes_var).grid(row=9, column=0, sticky="we",
                                                          pady=(0, 12))

        ttk.Button(form, text="Submit new request", command=self.on_submit).grid(
            row=10, column=0, sticky="we", pady=2)
        self.update_btn = ttk.Button(form, text="Save changes to selected",
                                     command=self.on_update, state="disabled")
        self.update_btn.grid(row=11, column=0, sticky="we", pady=2)
        ttk.Button(form, text="Clear form", command=self.clear_form).grid(
            row=12, column=0, sticky="we", pady=2)

        ttk.Label(form, text="Callouts are recorded as\napproved automatically.\n"
                             "Other types start as Pending.",
                  foreground="#555").grid(row=13, column=0, sticky="w", pady=(14, 0))

        right = ttk.Frame(tab)
        right.pack(side="left", fill="both", expand=True)

        bar = ttk.Frame(right)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Show:").pack(side="left")
        self.filter_var = tk.StringVar(value="All")
        f = ttk.Combobox(bar, textvariable=self.filter_var, state="readonly", width=12,
                         values=["All", *db.STATUSES])
        f.pack(side="left", padx=6)
        f.bind("<<ComboboxSelected>>", lambda e: self.refresh_requests())
        ttk.Button(bar, text="Deny", command=lambda: self.on_status("Denied")).pack(
            side="right")
        ttk.Button(bar, text="Approve", command=lambda: self.on_status("Approved")).pack(
            side="right", padx=6)

        frame, self.req_tree = make_tree(right, [
            ("id", "ID", 45), ("employee", "Employee", 140), ("type", "Type", 120),
            ("start", "Start", 90), ("end", "End", 90), ("days", "Days", 45),
            ("status", "Status", 80), ("notes", "Notes", 200), ("created", "Created", 160),
        ])
        frame.pack(fill="both", expand=True)
        self.req_tree.bind("<<TreeviewSelect>>", self.on_select_request)

    def refresh_requests(self):
        self.req_tree.delete(*self.req_tree.get_children())
        for r in db.list_time_off(self.filter_var.get()):
            self.req_tree.insert("", "end", iid=str(r["time_off_id"]), tags=(r["status"],),
                                 values=(r["time_off_id"], r["employee"], r["type_name"],
                                         r["start_date"], r["end_date"], r["days"],
                                         r["status"], r["notes"] or "", r["created_at"]))

    def _form_values(self):
        emp = self.emp_lookup.get(self.emp_var.get())
        typ = self.type_lookup.get(self.type_var.get())
        if emp is None:
            raise ValueError("Choose an employee.")
        if typ is None:
            raise ValueError("Choose an absence type.")
        return emp, typ, self.start_var.get(), self.end_var.get(), self.notes_var.get()

    def _confirm_overlaps(self, emp, start, end, exclude_id=None):
        overlaps = db.find_overlaps(emp, start, end, exclude_id)
        if not overlaps:
            return True
        lines = "\n".join(f"  #{o['time_off_id']} {o['type_name']} {o['start_date']} to "
                          f"{o['end_date']} ({o['status']})" for o in overlaps)
        return messagebox.askyesno(
            "Overlapping time off",
            f"This employee already has time off on these dates:\n\n{lines}\n\nSave anyway?")

    def on_submit(self):
        try:
            emp, typ, start, end, notes = self._form_values()
            if not self._confirm_overlaps(emp, start, end):
                return
            rid = db.create_request(emp, typ, start, end, notes)
        except ValueError as e:
            messagebox.showerror("Can't save", str(e))
            return
        self.flash(f"Saved request #{rid}.")
        self.clear_form()
        self.refresh_all()

    def on_update(self):
        if self.selected_request is None:
            return
        try:
            emp, typ, start, end, notes = self._form_values()
            if not self._confirm_overlaps(emp, start, end, self.selected_request):
                return
            db.update_request(self.selected_request, emp, typ, start, end, notes)
        except ValueError as e:
            messagebox.showerror("Can't save", str(e))
            return
        self.flash(f"Updated request #{self.selected_request}.")
        self.clear_form()
        self.refresh_all()

    def on_status(self, status):
        sel = self.req_tree.selection()
        if not sel:
            messagebox.showinfo("Nothing selected", "Select a request in the list first.")
            return
        rid = int(sel[0])
        db.set_status(rid, status)
        self.flash(f"Request #{rid} {status.lower()}.")
        self.refresh_all()
        if self.req_tree.exists(str(rid)):
            self.req_tree.selection_set(str(rid))

    def on_select_request(self, _event=None):
        sel = self.req_tree.selection()
        if not sel:
            return
        rid = int(sel[0])
        row = next((r for r in db.list_time_off() if r["time_off_id"] == rid), None)
        if row is None:
            return
        self.selected_request = rid
        emp_label = next((k for k, v in self.emp_lookup.items() if v == row["employee_id"]),
                         "")
        self.emp_var.set(emp_label)
        self.type_var.set(row["type_name"])
        self.start_var.set(row["start_date"])
        self.end_var.set(row["end_date"])
        self.notes_var.set(row["notes"] or "")
        self.update_btn.config(state="normal", text=f"Save changes to #{rid}")

    def clear_form(self):
        self.selected_request = None
        self.emp_var.set("")
        self.type_var.set("")
        self.start_var.set(date.today().isoformat())
        self.end_var.set(date.today().isoformat())
        self.notes_var.set("")
        self.update_btn.config(state="disabled", text="Save changes to selected")
        self.req_tree.selection_remove(*self.req_tree.selection())

    # ------------------------------------------------------------------
    # Daily staffing tab
    # ------------------------------------------------------------------
    def build_staffing_tab(self, tab):
        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Label(bar, text="Date (YYYY-MM-DD):").pack(side="left")
        self.day_var = tk.StringVar(value=date.today().isoformat())
        e = ttk.Entry(bar, textvariable=self.day_var, width=12)
        e.pack(side="left", padx=6)
        e.bind("<Return>", lambda ev: self.refresh_staffing())
        ttk.Button(bar, text="◀ Prev", command=lambda: self.shift_day(-1)).pack(side="left")
        ttk.Button(bar, text="Today", command=self.go_today).pack(side="left", padx=4)
        ttk.Button(bar, text="Next ▶", command=lambda: self.shift_day(1)).pack(side="left")
        ttk.Button(bar, text="Show", command=self.refresh_staffing).pack(side="left", padx=8)

        self.summary_lbl = ttk.Label(tab, font=("Segoe UI", 16, "bold"))
        self.summary_lbl.pack(anchor="w", pady=(0, 8))

        body = ttk.Frame(tab)
        body.pack(fill="both", expand=True)

        left = ttk.LabelFrame(body, text="Out / pending on this date", padding=6)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        frame, self.out_tree = make_tree(left, [
            ("employee", "Employee", 160), ("type", "Type", 130),
            ("dates", "Dates", 170), ("status", "Status", 90),
        ])
        frame.pack(fill="both", expand=True)

        right = ttk.LabelFrame(body, text=f"{OUTLOOK_DAYS}-day outlook "
                                          f"(red = fewer than {MIN_STAFF} available)",
                               padding=6)
        right.pack(side="left", fill="both", expand=True)
        frame, self.outlook_tree = make_tree(right, [
            ("date", "Date", 95), ("dow", "Day", 50), ("out", "Out", 50),
            ("pending", "Pending", 65), ("available", "Available", 80),
        ])
        frame.pack(fill="both", expand=True)

    def shift_day(self, n):
        try:
            d = db.parse_date(self.day_var.get())
        except ValueError:
            d = date.today()
        self.day_var.set((d + timedelta(days=n)).isoformat())
        self.refresh_staffing()

    def go_today(self):
        self.day_var.set(date.today().isoformat())
        self.refresh_staffing()

    def refresh_staffing(self):
        try:
            day = db.parse_date(self.day_var.get())
        except ValueError as e:
            messagebox.showerror("Bad date", str(e))
            return
        info = db.staffing_for_date(day)
        self.summary_lbl.config(
            text=f"{day:%A, %B %d, %Y}:  {info['available']} of {info['total']} available"
                 f"   ({len(info['out'])} out, {len(info['pending'])} pending)",
            foreground="#b02a37" if info["available"] < MIN_STAFF else "#1e7b34")

        self.out_tree.delete(*self.out_tree.get_children())
        for r in info["out"] + info["pending"]:
            self.out_tree.insert("", "end", tags=(r["status"],), values=(
                r["employee"], r["type_name"], f"{r['start_date']} to {r['end_date']}",
                r["status"]))

        self.outlook_tree.delete(*self.outlook_tree.get_children())
        for d in db.staffing_range(day, OUTLOOK_DAYS):
            dd = db.parse_date(d["date"])
            tags = ("low",) if d["available"] < MIN_STAFF else ()
            self.outlook_tree.insert("", "end", tags=tags, values=(
                d["date"], f"{dd:%a}", len(d["out"]), len(d["pending"]),
                f"{d['available']} / {d['total']}"))

    # ------------------------------------------------------------------
    # Employees tab
    # ------------------------------------------------------------------
    def build_employees_tab(self, tab):
        form = ttk.LabelFrame(tab, text="Add employee", padding=10)
        form.pack(side="left", fill="y", padx=(0, 10))
        self.first_var, self.last_var, self.pos_var = tk.StringVar(), tk.StringVar(), \
            tk.StringVar(value="Associate")
        for i, (label, var) in enumerate((("First name", self.first_var),
                                          ("Last name", self.last_var),
                                          ("Position", self.pos_var))):
            ttk.Label(form, text=label).grid(row=i * 2, column=0, sticky="w")
            ttk.Entry(form, textvariable=var, width=26).grid(row=i * 2 + 1, column=0,
                                                             sticky="we", pady=(0, 8))
        ttk.Button(form, text="Add employee", command=self.on_add_employee).grid(
            row=6, column=0, sticky="we", pady=2)
        ttk.Button(form, text="Toggle active / inactive",
                   command=self.on_toggle_employee).grid(row=7, column=0, sticky="we",
                                                         pady=(16, 2))
        ttk.Label(form, text="Inactive employees are hidden\nfrom requests and staffing.",
                  foreground="#555").grid(row=8, column=0, sticky="w", pady=(6, 0))

        frame, self.emp_tree = make_tree(tab, [
            ("id", "ID", 45), ("name", "Name", 180), ("position", "Position", 130),
            ("hired", "Hire date", 100), ("active", "Active", 70),
        ])
        frame.pack(side="left", fill="both", expand=True)
        self.emp_tree.tag_configure("inactive", foreground="#999")

    def refresh_employees(self):
        self.emp_tree.delete(*self.emp_tree.get_children())
        for e in db.list_employees():
            self.emp_tree.insert("", "end", iid=str(e["employee_id"]),
                                 tags=() if e["active"] else ("inactive",),
                                 values=(e["employee_id"],
                                         f"{e['last_name']}, {e['first_name']}",
                                         e["position"], e["hire_date"],
                                         "Yes" if e["active"] else "No"))

    def on_add_employee(self):
        try:
            eid = db.add_employee(self.first_var.get(), self.last_var.get(),
                                  self.pos_var.get())
        except ValueError as e:
            messagebox.showerror("Can't add", str(e))
            return
        self.first_var.set("")
        self.last_var.set("")
        self.flash(f"Added employee #{eid}.")
        self.refresh_all()

    def on_toggle_employee(self):
        sel = self.emp_tree.selection()
        if not sel:
            messagebox.showinfo("Nothing selected", "Select an employee in the list first.")
            return
        eid = int(sel[0])
        is_active = self.emp_tree.item(sel[0], "values")[4] == "Yes"
        db.set_employee_active(eid, not is_active)
        self.flash(f"Employee #{eid} marked {'inactive' if is_active else 'active'}.")
        self.refresh_all()

    # ------------------------------------------------------------------
    # Activity log tab
    # ------------------------------------------------------------------
    def build_log_tab(self, tab):
        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="Every action taken in the app is recorded here "
                            "(newest first).").pack(side="left")
        ttk.Button(bar, text="Refresh", command=self.refresh_log).pack(side="right")
        frame, self.log_tree = make_tree(tab, [
            ("id", "#", 45), ("ts", "Timestamp", 170), ("action", "Action", 160),
            ("req", "Request", 65), ("employee", "Employee", 140), ("details", "Details", 420),
        ])
        frame.pack(fill="both", expand=True)

    def refresh_log(self):
        self.log_tree.delete(*self.log_tree.get_children())
        for l in db.get_log():
            self.log_tree.insert("", "end", values=(
                l["log_id"], l["timestamp"], l["action"], l["time_off_id"] or "",
                l["employee"], l["details"] or ""))


if __name__ == "__main__":
    App().mainloop()
