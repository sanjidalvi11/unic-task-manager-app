# Unic Task Manager

Portfolio + private task/project/career/BI dashboard for Sanjid Alvi.
Purple/white, multi-page, Bootstrap 5 + Chart.js.

## Run on Windows (VS Code) — easiest way
1. Open the folder in VS Code. Open terminal.
2. `pip install -r requirements.txt`
3. `python manage.py runserver` → http://127.0.0.1:8000/

That's it. On the first run, runserver automatically creates the database
(migrate) and adds the starter portfolio data (seed). No `.env`, no manual
migrate/seed needed. `python run.py` does the same thing.

Optional, cleaner: `python -m venv venv`, then `venv\Scripts\activate`,
then steps 2–3. Or double-click `setup.bat` once, then `run.bat`.

Login email defaults to Sanjid's own Gmail, so OTP login works locally
with no setup: go to `/login/`, enter that email, and read the 6-digit
code printed in the runserver terminal. To use a different email, set
`OWNER_EMAIL` in the environment or `.env` (see `.env.example`).

Heavy/production packages (pandas, numpy, psycopg, gunicorn) are NOT
needed locally; they live in `requirements-optional.txt`.

## Login (OTP, owner only)
- Go to `/login/`, enter the approved email. A 6-digit code is emailed.
- Locally (no SMTP set), the code prints in the runserver terminal.
- Enter the code at `/login/verify/` within 10 minutes. It works once.
- Only the approved email can log in. No registration page exists.
- One session at a time: if you are logged in on another browser/device,
  log out there first. Locked out? Wait 2 hours or run
  `python manage.py clear_login_lock`.
- `createsuperuser` is NOT needed for OTP login. Only create one if you want
  Django admin at `/admin/`.

## Gmail OTP in production
Set env: `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=True`,
`EMAIL_HOST_USER=your-gmail`, `EMAIL_HOST_PASSWORD=<Gmail App Password>`
(Google Account → Security → App passwords; never use your main password).

## Data & privacy
- Public pages show only published projects/skills/experience/education/achievements.
- Tasks, job applications, clients, payments, contact messages and AI drafts are private.
- Add/edit everything through dashboard forms. No Excel upload needed.
  Reports page can export CSV/Excel.

## Tests
`python manage.py test`

## Data storage, JSON backup & restore
- All form data is saved in the database (SQLite `db.sqlite3` locally,
  PostgreSQL in production via `DATABASE_URL`). Data stays after logout
  and server restart — nothing important is kept only in memory.
- Uploaded images are stored as files under `media/`; the database keeps
  the file path reference. Back up `media/` together with the database.
- **Download backup:** login → Reports → "Download Full JSON Backup"
  (or per-section buttons). Includes projects, tasks, skills, experience,
  education, job applications, freelance clients (+projects/payments),
  project ideas and portfolio settings. Passwords, OTP codes, API keys
  and session data are never included.
- **Restore:** login → Reports → choose the `.json` file → Import.
  Duplicates (same name/title) are skipped by default, or choose
  "Update existing records". An invalid file imports nothing.
  Image paths in the backup point to files in `media/` — copy that
  folder too when moving to a new server.
- Resume download is a real PDF from saved data (`/resume/`);
  `/resume/?format=txt` gives the text version.
- Analytics/Dashboard filters (date range, category, status) apply
  server-side to KPIs and charts. Pandas/NumPy are used when installed,
  with a pure-Python fallback.
