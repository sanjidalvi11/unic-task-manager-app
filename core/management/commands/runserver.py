"""runserver with first-run auto-setup.

Subclasses Django's staticfiles runserver so static files keep working.
Auto-setup runs once, in the serving process only:
- with the autoreloader, only in the child (RUN_MAIN=true), not the watcher;
- with --noreload, in the single process.
Other commands (test, migrate, ...) are unaffected.
"""
import os
import sys

from django.contrib.staticfiles.management.commands.runserver import (
    Command as StaticRunserverCommand,
)


class Command(StaticRunserverCommand):
    help = "Run the dev server; on first run, auto-migrate and auto-seed."

    def handle(self, *args, **options):
        serving_process = (
            os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv
        )
        if serving_process:
            from core.autosetup import ensure_database

            ensure_database(stdout=self.stdout)
        super().handle(*args, **options)
