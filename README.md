# Staff Attendance & Time-Off Manager

A desktop app that replaces my Excel sheet for tracking staff callouts, scheduled
absences, vacation and holiday requests for a team of 20, and that works out
daily staffing automatically.

- **Frontend:** Tkinter (Python's built-in GUI toolkit)
- **Backend:** SQLite (`attendance.db`), with four related tables
- **Packaging:** PyInstaller, one-file Windows `.exe`

## Quick start

| What | How |
|---|---|
| Run the prebuilt app (Windows) | Double-click `exe\StaffAttendance.exe` |
| Build the .exe yourself (Windows) | Double-click `create_exe.bat` (needs Python 3.10+ on PATH) |
| Run from source (any OS) | `python app.py` |

The first time it runs, the app creates `attendance.db` next to itself with 20 sample
employees, 5 absence types and a few example requests.

## Features

- **Requests:** add, edit, approve or deny time off. Callouts are recorded as
  approved straight away; every other type starts as *Pending*. You get a warning
  if new time off overlaps an employee's existing time off.
- **Daily Staffing:** who is out (or pending) on any date, "N of 20 available",
  and a 14-day outlook. Days with fewer than 15 people available show in red.
- **Employees:** add staff and mark them active or inactive.
- **Activity Log:** every action, with a millisecond timestamp.

## Database design

```
employees (employee_id PK, first_name, last_name, position, hire_date, active)
absence_types (absence_type_id PK, name, requires_approval)
time_off (time_off_id PK, employee_id FK, absence_type_id FK,
          start_date, end_date, status [Pending|Approved|Denied],
          notes, created_at, updated_at)
activity_log (log_id PK, timestamp, action, time_off_id FK, employee_id FK, details)
```

How an action gets recorded (this mirrors the travel/event example in the assignment):

```
time_off:     time_off_id = 7, employee_id = 5, absence_type_id = 3 (Vacation),
              start_date = 2026-12-07, end_date = 2026-12-11, status = Pending
activity_log: timestamp = 2026-12-04 10:15:02.481, action = CREATE_REQUEST, time_off_id = 7
...manager approves...
time_off:     status = Approved
activity_log: timestamp = 2026-12-04 10:16:40.019, action = APPROVE_REQUEST, time_off_id = 7
```

Logged actions: `DATABASE_CREATED`, `CREATE_REQUEST`, `RECORD_CALLOUT`, `UPDATE_REQUEST`,
`APPROVE_REQUEST`, `DENY_REQUEST`, `ADD_EMPLOYEE`, `ACTIVATE_EMPLOYEE`, `DEACTIVATE_EMPLOYEE`.

## Files

| File | Purpose |
|---|---|
| `app.py` | Frontend: Tkinter windows, tabs and buttons |
| `database.py` | Backend: schema, seed data, all queries and logging |
| `create_exe.bat` | Builds `exe\StaffAttendance.exe` with PyInstaller |
| `requirements.txt` | Build dependency (PyInstaller) |
| `exe/StaffAttendance.exe` | Example build |
| `AI_USAGE.md` | How AI was used and what was difficult |
| `.github/workflows/build-exe.yml` | Optional: builds the .exe on GitHub's Windows machines |

## AI USAGE 


## Tools used
- **Claude Code**

## How I used AI
1 . **Picking the tech.** It recommended Tkinter and sqlite3 because both come with
   Python, so PyInstaller has fewer dependencies to bundle and the .exe build is
   more reliable.
2. **Generating code.** Claude wrote the first versions of `database.py` (schema, seed
   data, queries, activity logging), `app.py` (the four-tab interface),
   `create_exe.bat` and the README.
3. **Design decisions I made / changed:** [e.g. which absence types we actually use,
   the minimum-staffing threshold of 15, whether callouts need approval, ...]
4. **Testing / debugging:** [what you tested, what broke, and how you fixed it,
   with or without AI]

## Difficulties encountered

- **Building a Windows .exe from a Mac.** I develop on macOS, but PyInstaller
  can't cross-compile, so the .exe has to be built on Windows.

- **Where the database is saved inside the .exe.** A one-file PyInstaller app
  unpacks to a temporary folder that is deleted on exit, so a database stored "next
  to the script" would be lost. `database.app_dir()` checks `sys.frozen` and saves
  `attendance.db` next to the .exe instead.


