#!/usr/bin/env python
"""Easiest way to start Unic Task Manager:  python run.py

Same as `python manage.py runserver` (first run auto-migrates and seeds).
Extra arguments pass through, e.g. `python run.py 8001`.
"""
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line

    args = sys.argv[1:]
    execute_from_command_line([sys.argv[0], "runserver", *args])
