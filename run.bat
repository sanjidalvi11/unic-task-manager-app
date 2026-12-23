@echo off
if exist venv\Scripts\activate.bat call venv\Scripts\activate
python manage.py runserver
pause
