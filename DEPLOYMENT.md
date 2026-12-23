# Deployment

## Environment variables
`SECRET_KEY` (long random), `DEBUG=False`, `ALLOWED_HOSTS=your-domain`,
`OWNER_EMAIL=your-approved-gmail`, `DATABASE_URL=postgres://...` (optional;
SQLite otherwise), `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`,
`SECURE_SSL_REDIRECT=True` (behind HTTPS), Gmail SMTP vars (see README),
optional `AI_API_KEY` + `AI_API_URL`.

## Generic (gunicorn)
```
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_portfolio
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```
WhiteNoise serves static files. Serve media uploads from your host/storage.

## PythonAnywhere (free)
1. Upload project, create virtualenv, `pip install -r requirements.txt`.
2. Web tab: WSGI file points to `config.wsgi.application`; set env vars in WSGI file
   (`os.environ['OWNER_EMAIL']=...` etc.) — never commit real values.
3. Run migrate + seed + collectstatic in a Bash console.
4. Map `/static/` to `staticfiles/` and `/media/` to `media/`. Reload.
Note: free PythonAnywhere blocks outbound SMTP to Gmail; OTP email needs a paid
plan or an email API. Until then, do not expose the dashboard publicly.

## Security checklist
- Strong SECRET_KEY, DEBUG=False, HTTPS on, secure cookies on.
- OWNER_EMAIL is the only login identity; keep the OTP inbox secure.
- Back up the database; exports in Reports contain private data — store safely.
- Back up database + `media/` folder together; JSON backup in Reports
  (owner-only) restores records but image files themselves live in `media/`.
