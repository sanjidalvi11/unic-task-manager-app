# Unic Task Manager — Architecture

Owner: Sanjid Alvi. Public portfolio + private productivity/career/BI dashboard.

## Architecture
- Django 5, server-rendered templates, Bootstrap 5 + Chart.js (CDN), purple/white SaaS UI, dark/light toggle (localStorage).
- SQLite locally; PostgreSQL when `DATABASE_URL` is set.
- Pandas/NumPy/openpyxl are in requirements for analytics/Excel export; code falls back gracefully (CSV) if openpyxl is unavailable, so the app runs without them.
- AI: local rule-based engine in `core/ai.py`; optional external API via `AI_API_KEY` + `AI_API_URL` env vars. If unset/failing, local engine answers. AI never invents experience/clients/results; drafts need owner approval.

### App structure deviation (documented)
Spec section 23 lists 11 apps. This build consolidates into one `core` app (models/views/forms/ai/middleware) plus `config`, because a single-owner app with shared models is simpler to maintain and migrate. URLs, templates and permissions are still separated into public / dashboard / auth layouts. Splitting into apps later is possible without data loss.

## Database design
User, UserProfile, PortfolioSettings (singleton public content), ProjectCategory,
Project (owner, category, status, visibility private/public/featured, is_published,
is_case_study, progress, detail sections), ProjectImage, ProjectMilestone,
Task (owner, project, priority, status, dates, overdue), Skill, Experience,
Education, Achievement, JobApplication, FreelanceClient, FreelanceProject,
Payment, ProjectIdea, AIContentDraft, ContactMessage, ActivityLog,
OTPCode (hashed, expiry, attempts, single-use), ActiveSession (single-session lock).
All private models carry `owner` + timestamps; public content carries publish flags.

## URL structure
Public: `/` `/portfolio/` `/portfolio/featured/` `/portfolio/case-studies/`
`/project/<slug>/` `/experience/` `/skills/` `/journey/` (+completed/in-progress/upcoming)
`/analytics/` (public aggregates only) `/contact/` `/resume/` `/login/` `/login/verify/`
Private (login required): `/dashboard/` tasks, projects (+preview/publish/milestone/screenshot),
portfolio-manager, experience, skills, education, achievements, jobs, clients,
freelance-projects, payments, analytics (BI), reports (+CSV/Excel export),
settings, ai-idea (+save/edit/convert), ai-assistant (+approve/reject), ai-insights.

## Privacy design (critical)
- Login: approved email only (`OWNER_EMAIL` env). No public registration.
  Response is identical for approved/unapproved emails (approved email is not revealed).
- OTP: 6 digits, stored hashed, 10-minute expiry, single-use, max 5 attempts,
  max 3 codes per 15 minutes.
- Single active session: while the owner is logged in somewhere, a second login
  is blocked (existing session is not kicked). Logout frees it; 2-hour idle
  expiry frees it; `python manage.py clear_login_lock` is owner recovery.
- Public querysets filter `is_published=True AND visibility in (public, featured)`.
  Private projects/tasks/jobs/clients/payments/messages/drafts never render publicly;
  public analytics uses published aggregates only (tested for leaks).
- Private querysets are owner-scoped; other users get 404. Related-object choices
  in forms are limited to the owner's records.
- CSRF on all forms, HttpOnly session cookie, secure-cookie/SSL flags via env,
  contact messages visible only in the private Portfolio Manager.

## Roadmap (spec phases)
1 Setup/DB/templates/nav ✔ · 2 Public pages ✔ · 3 OTP auth + dashboard ✔ ·
4 Tasks/projects/publishing ✔ · 5 Jobs/clients/experience/skills forms ✔ ·
6 BI analytics/KPIs/charts ✔ · 7 AI generator/assistant/insights ✔ ·
8 Tests/security/deployment docs ✔ (this build implements all 8 functionally)

## Data storage & JSON backup (added phase)
- Django ORM only: SQLite local, PostgreSQL via `DATABASE_URL` production.
  Forms/portfolio/analytics all read saved DB rows; data persists across
  logout/restart (tested with logout + fresh DB connection).
- `core/backup.py`: allow-list JSON export (9 sections: projects incl.
  category/milestones/screenshot paths, tasks, skills, experience,
  education, job applications, freelance clients+projects+payments,
  project ideas, portfolio settings) in a versioned envelope
  (`app`, `schema_version`, `exported_at`, `counts`, `data`).
  Never exports passwords/OTP/API keys/session data/auth records.
- Import: owner-only, 5 MB limit, full schema/enum/type validation before
  any write, transactional (invalid = nothing imported), sensitive keys
  stripped/ignored, users/auth never imported, natural-key duplicate
  detection with skip (default) / update modes, created/updated/skipped
  report. URLs: `/dashboard/reports/backup.json` (+`?section=`),
  `/dashboard/reports/backup/import/`.
- Media: `MEDIA_ROOT=media/`, `MEDIA_URL=media/`, served in dev via
  `config/urls.py`; production serves/backups media separately.
  Image uploads validated (PNG/JPG/GIF/WebP, max 5 MB) in `core/forms.py`.
  `media/`, `db.sqlite3`, `staticfiles/`, `.env` are in `.gitignore`.
- Analytics filters: `core/analytics_engine.py` parses date_from/date_to/
  category/status and applies them server-side to KPIs + Chart.js data on
  Dashboard and BI Analytics. Pandas/NumPy used for means/monthly grouping
  when installed, identical pure-Python fallback otherwise.
- Resume: `core/resume_pdf.py` generates a real PDF from published DB data
  (reportlab if present, built-in PDF writer otherwise, no new dependency);
  `?format=txt` keeps the text version.
- Migrations: none needed for this phase (`makemigrations --check` clean).
