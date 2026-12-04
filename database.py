"""
Backend for the Staff Attendance & Time-Off Manager.

All data lives in a single SQLite file (attendance.db) with four related tables:
    employees       - who works here
    absence_types   - Callout, Vacation, Holiday Request, ...
    time_off        - each absence / request, its dates and approval status
    activity_log    - every user action, with a timestamp

Every function that changes data also writes a row to activity_log.
"""
import os
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta

STATUSES = ("Pending", "Approved", "Denied")


def app_dir():
    """Folder the database lives in.

    When PyInstaller builds a one-file .exe, __file__ points into a temporary
    folder that is deleted on exit, so the database must sit next to the .exe
    instead (sys.executable) or every record would be lost on close.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DB_PATH = os.path.join(app_dir(), "attendance.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees (
    employee_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name    TEXT    NOT NULL,
    last_name     TEXT    NOT NULL,
    position      TEXT,
    hire_date     TEXT,
    active        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS absence_types (
    absence_type_id   INTEGER PRIMARY KEY,
    name              TEXT    NOT NULL UNIQUE,
    requires_approval INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS time_off (
    time_off_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id     INTEGER NOT NULL REFERENCES employees(employee_id),
    absence_type_id INTEGER NOT NULL REFERENCES absence_types(absence_type_id),
    start_date      TEXT    NOT NULL,
    end_date        TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'Pending'
                    CHECK (status IN ('Pending', 'Approved', 'Denied')),
    notes           TEXT,
    created_at      TEXT    NOT NULL,
    updated_at      TEXT
);

CREATE TABLE IF NOT EXISTS activity_log (
    log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   TEXT    NOT NULL,
    action      TEXT    NOT NULL,
    time_off_id INTEGER REFERENCES time_off(time_off_id),
    employee_id INTEGER REFERENCES employees(employee_id),
    details     TEXT
);
"""

SEED_ABSENCE_TYPES = [
    # (id, name, requires_approval)
    (1, "Callout", 0),            # same-day call-out: recorded, not approved
    (2, "Scheduled Absence", 1),
    (3, "Vacation", 1),
    (4, "Holiday Request", 1),
    (5, "Personal Day", 1),
]

SEED_EMPLOYEES = [
    ("Ana", "Lopez", "Supervisor"), ("Ben", "Carter", "Shift Lead"),
    ("Chloe", "Nguyen", "Shift Lead"), ("David", "Kim", "Associate"),
    ("Elena", "Garcia", "Associate"), ("Frank", "Miller", "Associate"),
    ("Grace", "Patel", "Associate"), ("Hector", "Ruiz", "Associate"),
    ("Isabel", "Torres", "Associate"), ("James", "Brown", "Associate"),
    ("Karen", "Wilson", "Associate"), ("Luis", "Martinez", "Associate"),
    ("Maya", "Johnson", "Associate"), ("Noah", "Davis", "Associate"),
    ("Olivia", "Clark", "Associate"), ("Pedro", "Sanchez", "Associate"),
    ("Quinn", "Lewis", "Associate"), ("Rosa", "Hernandez", "Associate"),
    ("Sam", "Walker", "Associate"), ("Tina", "Young", "Associate"),
]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def now_ts():
    """Timestamp like 2026-08-01 05:28:14.112"""
    return datetime.now().isoformat(sep=" ", timespec="milliseconds")


def parse_date(text):
    """Turn 'YYYY-MM-DD' into a date, with a friendly error."""
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        raise ValueError(f"'{text}' is not a valid date. Use YYYY-MM-DD.")


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def log_action(conn, action, details="", time_off_id=None, employee_id=None):
    conn.execute(
        "INSERT INTO activity_log (timestamp, action, time_off_id, employee_id, details) "
        "VALUES (?, ?, ?, ?, ?)",
        (now_ts(), action, time_off_id, employee_id, details),
    )


def _employee_name(conn, employee_id):
    row = conn.execute(
        "SELECT first_name || ' ' || last_name FROM employees WHERE employee_id = ?",
        (employee_id,),
    ).fetchone()
    if row is None:
        raise ValueError("Employee not found.")
    return row[0]


def _type_row(conn, absence_type_id):
    row = conn.execute(
        "SELECT * FROM absence_types WHERE absence_type_id = ?", (absence_type_id,)
    ).fetchone()
    if row is None:
        raise ValueError("Absence type not found.")
    return row


# --------------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------------
def init_db(seed=True):
    """Create tables if needed and fill in starter data on first run."""
    with connect() as conn:
        conn.executescript(SCHEMA)
        first_run = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0
        if first_run and seed:
            conn.executemany(
                "INSERT OR IGNORE INTO absence_types VALUES (?, ?, ?)", SEED_ABSENCE_TYPES
            )
            hire = date.today().replace(month=1, day=1).isoformat()
            conn.executemany(
                "INSERT INTO employees (first_name, last_name, position, hire_date) "
                "VALUES (?, ?, ?, ?)",
                [(f, l, p, hire) for f, l, p in SEED_EMPLOYEES],
            )
            log_action(conn, "DATABASE_CREATED",
                       f"Seeded {len(SEED_EMPLOYEES)} employees and "
                       f"{len(SEED_ABSENCE_TYPES)} absence types")
    if first_run and seed:
        _seed_sample_requests()


def _seed_sample_requests():
    """A few example records so the staffing views aren't empty on first launch."""
    t = date.today()
    d = lambda n: (t + timedelta(days=n)).isoformat()
    create_request(4, 1, d(0), d(0), "Sick - called in at 6am")
    rid = create_request(5, 3, d(3), d(7), "Family trip")
    set_status(rid, "Approved")
    rid = create_request(9, 3, d(5), d(9), "Beach week")
    set_status(rid, "Approved")
    create_request(12, 4, d(14), d(15), "Holiday travel")
    rid = create_request(15, 5, d(6), d(6), "Appointment")
    set_status(rid, "Denied")


# --------------------------------------------------------------------------
# Lookups
# --------------------------------------------------------------------------
def list_employees(active_only=False):
    sql = "SELECT * FROM employees"
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY last_name, first_name"
    with connect() as conn:
        return conn.execute(sql).fetchall()


def list_absence_types():
    with connect() as conn:
        return conn.execute("SELECT * FROM absence_types ORDER BY absence_type_id").fetchall()


# --------------------------------------------------------------------------
# Employees
# --------------------------------------------------------------------------
def add_employee(first_name, last_name, position=""):
    first_name, last_name = first_name.strip(), last_name.strip()
    if not first_name or not last_name:
        raise ValueError("First and last name are required.")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO employees (first_name, last_name, position, hire_date) "
            "VALUES (?, ?, ?, ?)",
            (first_name, last_name, position.strip(), date.today().isoformat()),
        )
        emp_id = cur.lastrowid
        log_action(conn, "ADD_EMPLOYEE", f"Added {first_name} {last_name} ({position})",
                   employee_id=emp_id)
        return emp_id


def set_employee_active(employee_id, active):
    with connect() as conn:
        name = _employee_name(conn, employee_id)
        conn.execute("UPDATE employees SET active = ? WHERE employee_id = ?",
                     (1 if active else 0, employee_id))
        log_action(conn, "ACTIVATE_EMPLOYEE" if active else "DEACTIVATE_EMPLOYEE",
                   f"{name} marked {'active' if active else 'inactive'}",
                   employee_id=employee_id)


# --------------------------------------------------------------------------
# Time off
# --------------------------------------------------------------------------
def _validate_dates(start, end):
    s, e = parse_date(start), parse_date(end)
    if e < s:
        raise ValueError("End date cannot be before start date.")
    return s.isoformat(), e.isoformat()


def find_overlaps(employee_id, start, end, exclude_id=None):
    """Existing pending/approved records for this employee that overlap the dates."""
    start, end = _validate_dates(start, end)
    with connect() as conn:
        return conn.execute(
            """SELECT t.*, a.name AS type_name FROM time_off t
               JOIN absence_types a ON a.absence_type_id = t.absence_type_id
               WHERE t.employee_id = ? AND t.status IN ('Pending', 'Approved')
                 AND t.start_date <= ? AND t.end_date >= ?
                 AND t.time_off_id != ?""",
            (employee_id, end, start, exclude_id or -1),
        ).fetchall()


def create_request(employee_id, absence_type_id, start, end, notes=""):
    """Add a time-off record. Types that don't need approval (Callout) are
    recorded as Approved right away. Returns the new time_off_id."""
    start, end = _validate_dates(start, end)
    with connect() as conn:
        name = _employee_name(conn, employee_id)
        atype = _type_row(conn, absence_type_id)
        status = "Pending" if atype["requires_approval"] else "Approved"
        ts = now_ts()
        cur = conn.execute(
            """INSERT INTO time_off (employee_id, absence_type_id, start_date, end_date,
                                     status, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (employee_id, absence_type_id, start, end, status, notes.strip(), ts),
        )
        rid = cur.lastrowid
        action = "CREATE_REQUEST" if atype["requires_approval"] else "RECORD_CALLOUT"
        log_action(conn, action,
                   f"{name}: {atype['name']} {start} to {end} (status {status})",
                   time_off_id=rid, employee_id=employee_id)
        return rid


def update_request(time_off_id, employee_id, absence_type_id, start, end, notes=""):
    """Edit an existing record. Edited requests go back to Pending if their
    type needs approval."""
    start, end = _validate_dates(start, end)
    with connect() as conn:
        old = conn.execute("SELECT * FROM time_off WHERE time_off_id = ?",
                           (time_off_id,)).fetchone()
        if old is None:
            raise ValueError("Request not found.")
        name = _employee_name(conn, employee_id)
        atype = _type_row(conn, absence_type_id)
        status = "Pending" if atype["requires_approval"] else "Approved"
        conn.execute(
            """UPDATE time_off SET employee_id = ?, absence_type_id = ?, start_date = ?,
                   end_date = ?, notes = ?, status = ?, updated_at = ?
               WHERE time_off_id = ?""",
            (employee_id, absence_type_id, start, end, notes.strip(), status, now_ts(),
             time_off_id),
        )
        log_action(conn, "UPDATE_REQUEST",
                   f"{name}: was {old['start_date']} to {old['end_date']} "
                   f"({old['status']}), now {atype['name']} {start} to {end} ({status})",
                   time_off_id=time_off_id, employee_id=employee_id)


def set_status(time_off_id, status):
    """Approve or deny a request."""
    if status not in STATUSES:
        raise ValueError(f"Unknown status {status}")
    with connect() as conn:
        row = conn.execute("SELECT * FROM time_off WHERE time_off_id = ?",
                           (time_off_id,)).fetchone()
        if row is None:
            raise ValueError("Request not found.")
        name = _employee_name(conn, row["employee_id"])
        conn.execute("UPDATE time_off SET status = ?, updated_at = ? WHERE time_off_id = ?",
                     (status, now_ts(), time_off_id))
        action = {"Approved": "APPROVE_REQUEST", "Denied": "DENY_REQUEST"}.get(
            status, "RESET_REQUEST")
        log_action(conn, action,
                   f"{name}: {row['start_date']} to {row['end_date']} "
                   f"{row['status']} -> {status}",
                   time_off_id=time_off_id, employee_id=row["employee_id"])


def list_time_off(status=None):
    sql = """SELECT t.*, e.first_name || ' ' || e.last_name AS employee,
                    a.name AS type_name,
                    CAST(julianday(t.end_date) - julianday(t.start_date) + 1 AS INTEGER) AS days
             FROM time_off t
             JOIN employees e ON e.employee_id = t.employee_id
             JOIN absence_types a ON a.absence_type_id = t.absence_type_id"""
    params = ()
    if status and status != "All":
        sql += " WHERE t.status = ?"
        params = (status,)
    sql += " ORDER BY t.start_date DESC, t.time_off_id DESC"
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


# --------------------------------------------------------------------------
# Staffing
# --------------------------------------------------------------------------
def staffing_for_date(day):
    """Who is out on a given date and how many people are available."""
    day = parse_date(day).isoformat() if isinstance(day, str) else day.isoformat()
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) FROM employees WHERE active = 1").fetchone()[0]
        rows = conn.execute(
            """SELECT t.*, e.first_name || ' ' || e.last_name AS employee,
                      a.name AS type_name
               FROM time_off t
               JOIN employees e ON e.employee_id = t.employee_id
               JOIN absence_types a ON a.absence_type_id = t.absence_type_id
               WHERE e.active = 1 AND t.status IN ('Approved', 'Pending')
                 AND t.start_date <= ? AND t.end_date >= ?
               ORDER BY t.status, employee""",
            (day, day),
        ).fetchall()
    approved = [r for r in rows if r["status"] == "Approved"]
    pending = [r for r in rows if r["status"] == "Pending"]
    out_ids = {r["employee_id"] for r in approved}
    return {
        "date": day,
        "total": total,
        "out": approved,
        "pending": pending,
        "available": total - len(out_ids),
    }


def staffing_range(start, days=14):
    start = parse_date(start) if isinstance(start, str) else start
    return [staffing_for_date(start + timedelta(days=i)) for i in range(days)]


# --------------------------------------------------------------------------
# Activity log
# --------------------------------------------------------------------------
def get_log(limit=500):
    with connect() as conn:
        return conn.execute(
            """SELECT l.*, COALESCE(e.first_name || ' ' || e.last_name, '') AS employee
               FROM activity_log l
               LEFT JOIN employees e ON e.employee_id = l.employee_id
               ORDER BY l.log_id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
