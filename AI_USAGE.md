# AI Usage & Difficulties

> DRAFT. Edit this in your own words. Fill in the [brackets], and delete
> anything that isn't true for you.

## Tools used
- **Claude Code** (Anthropic's AI coding assistant, in the Claude desktop app)

## How I used AI

1. **Scoping the project.** I gave Claude the assignment requirements and my approved
   proposal and asked whether it was realistic in about 4 hours. It suggested a
   time budget and pointed out which features to cut (logins, Excel import, a
   calendar widget, charts) and which were essential.
2. **Picking the tech.** It recommended Tkinter and sqlite3 because both come with
   Python, so PyInstaller has fewer dependencies to bundle and the .exe build is
   more reliable.
3. **Generating code.** Claude wrote the first versions of `database.py` (schema, seed
   data, queries, activity logging), `app.py` (the four-tab interface),
   `create_exe.bat` and the README.
4. **Design decisions I made / changed:** [e.g. which absence types we actually use,
   the minimum-staffing threshold of 15, whether callouts need approval, ...]
5. **Testing / debugging:** [what you tested, what broke, and how you fixed it,
   with or without AI]

## Difficulties encountered

- **Building a Windows .exe from a Mac.** I develop on macOS, but PyInstaller
  can't cross-compile, so the .exe has to be built on Windows.
  [How you solved it: a Windows PC / VM / the GitHub Actions workflow in
  `.github/workflows/build-exe.yml`.]
- **Where the database is saved inside the .exe.** A one-file PyInstaller app
  unpacks to a temporary folder that is deleted on exit, so a database stored "next
  to the script" would be lost. `database.app_dir()` checks `sys.frozen` and saves
  `attendance.db` next to the .exe instead.
- **Time pressure.** I had to cut scope to finish on the due date. [What you'd add
  with more time: login/roles, Excel import/export, calendar picker, PTO balances...]
- [Antivirus / SmartScreen warning on the unsigned .exe? Anything else?]

## Reflection
[2-4 sentences: where AI saved time, where you still had to understand and check
its output yourself, and what you learned.]

## Journal
| Time | What I did |
|---|---|
| [time] | Gave Claude the requirements and proposal, agreed on scope |
| [time] | Generated the database layer and GUI; ran it locally |
| [time] | |
