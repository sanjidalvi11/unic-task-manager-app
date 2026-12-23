@echo off
python -m venv venv
call venv\Scripts\activate
pip install -r requirements.txt
echo Setup done. Now double-click run.bat
pause
