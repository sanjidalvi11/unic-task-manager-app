"""First-run auto-setup for local development.

Called only by the custom ``runserver`` command (never by tests, migrate,
or other management commands). It makes a fresh copy work with just:

    pip install -r requirements.txt
    python manage.py runserver

- Applies pending migrations if the database/tables are missing or outdated.
- Seeds the honest starter portfolio data if it is empty.
Both steps are idempotent, so later runs do nothing.
Set UNIC_AUTO_SETUP=0 to disable.
"""
import os

from django.core.management import call_command
from django.db import connection


def _pending_migrations():
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    targets = executor.loader.graph.leaf_nodes()
    return bool(executor.migration_plan(targets))


def ensure_database(stdout=None):
    """Migrate + seed if needed. Returns list of actions taken."""
    if os.environ.get("UNIC_AUTO_SETUP", "1").strip().lower() in ("0", "false", "no"):
        return []
    actions = []
    tables = set(connection.introspection.table_names())
    if "core_project" not in tables or _pending_migrations():
        if stdout:
            stdout.write("First run: setting up database (migrate)...")
        call_command("migrate", interactive=False, verbosity=1)
        actions.append("migrate")

    from .models import Project, Skill

    if not Skill.objects.exists() and not Project.objects.exists():
        if stdout:
            stdout.write("First run: adding starter portfolio data (seed)...")
        call_command("seed_portfolio")
        actions.append("seed")
    return actions
