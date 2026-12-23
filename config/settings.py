import os
from pathlib import Path
from urllib.parse import urlparse, unquote
BASE_DIR=Path(__file__).resolve().parent.parent
def env(k,d=''):
    return os.environ.get(k,d)
SECRET_KEY=env('SECRET_KEY','dev-only-change-me')
DEBUG=env('DEBUG','True').lower() in ('1','true','yes')
ALLOWED_HOSTS=[h.strip() for h in env('ALLOWED_HOSTS','127.0.0.1,localhost').split(',') if h.strip()]
# Local default is Sanjid's own email so OTP login works with no .env.
# Change it anytime with the OWNER_EMAIL environment variable / .env.
OWNER_EMAIL=env('OWNER_EMAIL','sanjidalvi1@gmail.com').strip().lower()
AI_API_KEY=env('AI_API_KEY'); AI_API_URL=env('AI_API_URL')
# 'core' before staticfiles so its runserver (first-run auto-setup) wins.
INSTALLED_APPS=['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','core','django.contrib.staticfiles']
MIDDLEWARE=['django.middleware.security.SecurityMiddleware','whitenoise.middleware.WhiteNoiseMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','core.middleware.SingleSessionMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF='config.urls'
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'templates'],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages','core.context_processors.site']}}]
WSGI_APPLICATION='config.wsgi.application'; ASGI_APPLICATION='config.asgi.application'
dburl=env('DATABASE_URL')
if dburl:
    u=urlparse(dburl)
    DATABASES={'default':{'ENGINE':'django.db.backends.postgresql','NAME':u.path.lstrip('/'),'USER':unquote(u.username or ''),'PASSWORD':unquote(u.password or ''),'HOST':u.hostname,'PORT':u.port or 5432}}
else:
    DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'db.sqlite3'}}
AUTH_PASSWORD_VALIDATORS=[{'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'},{'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},{'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'}]
LANGUAGE_CODE='en-us'; TIME_ZONE='Asia/Dhaka'; USE_I18N=True; USE_TZ=True
STATIC_URL='static/'; STATICFILES_DIRS=[BASE_DIR/'static']; STATIC_ROOT=BASE_DIR/'staticfiles'
# Uploaded images: files live under media/, DB stores the reference path.
# In production serve MEDIA_ROOT via web server / object storage, back it up with the DB.
MEDIA_URL='media/'; MEDIA_ROOT=BASE_DIR/'media'
DATA_UPLOAD_MAX_MEMORY_SIZE=5*1024*1024
FILE_UPLOAD_MAX_MEMORY_SIZE=5*1024*1024
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
LOGIN_URL='login'; LOGIN_REDIRECT_URL='dashboard'
SESSION_COOKIE_AGE=60*60*2; SESSION_SAVE_EVERY_REQUEST=True
SESSION_COOKIE_HTTPONLY=True; CSRF_COOKIE_HTTPONLY=False
SESSION_COOKIE_SECURE=env('SESSION_COOKIE_SECURE','False').lower()=='true'
CSRF_COOKIE_SECURE=env('CSRF_COOKIE_SECURE','False').lower()=='true'
SECURE_SSL_REDIRECT=env('SECURE_SSL_REDIRECT','False').lower()=='true'
if env('EMAIL_HOST'):
    EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST=env('EMAIL_HOST'); EMAIL_PORT=int(env('EMAIL_PORT','587'))
    EMAIL_HOST_USER=env('EMAIL_HOST_USER'); EMAIL_HOST_PASSWORD=env('EMAIL_HOST_PASSWORD')
    EMAIL_USE_TLS=env('EMAIL_USE_TLS','True').lower()=='true'
else:
    EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL=env('DEFAULT_FROM_EMAIL','Unic Task Manager <no-reply@example.com>')
