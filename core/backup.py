"""JSON backup export / import for Unic Task Manager.

Privacy rules:
- Export is owner-scoped and built from an explicit allow-list of fields.
  Passwords, OTP codes/hashes, API keys, session keys/tokens and auth
  records are never exported.
- Import strips/ignores sensitive keys, never imports users/auth, validates
  the whole file first, and runs in a transaction: an invalid file imports
  nothing. Duplicates are detected by natural keys (skip by default, or
  update existing when the owner chooses that mode).
"""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from .models import (
    Education, Experience, FreelanceClient, FreelanceProject, JobApplication,
    Payment, PortfolioSettings, Project, ProjectCategory, ProjectIdea, Skill, Task,
)

APP_NAME = 'Unic Task Manager'
SCHEMA_VERSION = 1
SECTIONS = [
    'projects', 'tasks', 'skills', 'experience', 'education',
    'job_applications', 'freelance_clients', 'project_ideas',
    'portfolio_settings',
]
SENSITIVE_KEYS = {
    'password', 'password_hash', 'otp', 'otp_code', 'code_hash', 'api_key',
    'ai_api_key', 'secret', 'secret_key', 'session', 'session_key',
    'session_token', 'token', 'access_token', 'refresh_token', 'auth',
    'user', 'users', 'owner', 'owner_id', 'is_staff', 'is_superuser',
}
MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_ROWS_PER_SECTION = 5000


def _d(value):
    return value.isoformat() if value else None


def _img(field):
    """Image reference as a media-relative path (never binary data)."""
    return field.name if field else None


# ---------------------------------------------------------------- export
def export_data(user, section=None):
    sections = [section] if section in SECTIONS else list(SECTIONS)
    data = {}
    if 'projects' in sections:
        data['projects'] = [{
            'name': p.name, 'slug': p.slug,
            'category': p.category.name if p.category else None,
            'description': p.description, 'overview': p.overview,
            'problem': p.problem, 'objectives': p.objectives,
            'solution': p.solution, 'features': p.features,
            'process': p.process, 'challenges': p.challenges,
            'results': p.results, 'lessons': p.lessons,
            'technologies': p.technologies, 'status': p.status,
            'visibility': p.visibility, 'is_published': p.is_published,
            'is_case_study': p.is_case_study, 'progress': p.progress,
            'deadline': _d(p.deadline), 'github_url': p.github_url,
            'live_url': p.live_url, 'image': _img(p.image),
            'sort_order': p.sort_order,
            'milestones': [{'title': m.title, 'description': m.description,
                            'due_date': _d(m.due_date), 'is_done': m.is_done}
                           for m in p.milestones.all()],
            'screenshots': [{'image': _img(i.image), 'caption': i.caption}
                            for i in p.images.all()],
        } for p in Project.objects.filter(owner=user).select_related('category')
            .prefetch_related('milestones', 'images')]
    if 'tasks' in sections:
        data['tasks'] = [{
            'title': t.title, 'description': t.description,
            'category': t.category, 'priority': t.priority, 'status': t.status,
            'start_date': _d(t.start_date), 'deadline': _d(t.deadline),
            'notes': t.notes,
            'project_slug': t.project.slug if t.project else None,
            'project_name': t.project.name if t.project else None,
        } for t in Task.objects.filter(owner=user).select_related('project')]
    if 'skills' in sections:
        data['skills'] = [{
            'name': s.name, 'category': s.category,
            'proficiency': s.proficiency, 'description': s.description,
            'is_published': s.is_published,
            'related_project_slugs': list(s.related_projects.values_list('slug', flat=True)),
        } for s in Skill.objects.filter(owner=user).prefetch_related('related_projects')]
    if 'experience' in sections:
        data['experience'] = [{
            'company': e.company, 'position': e.position,
            'start_date': _d(e.start_date), 'end_date': _d(e.end_date),
            'is_current': e.is_current, 'responsibilities': e.responsibilities,
            'technologies': e.technologies, 'achievements': e.achievements,
            'is_published': e.is_published,
        } for e in Experience.objects.filter(owner=user)]
    if 'education' in sections:
        data['education'] = [{
            'institution': e.institution, 'degree': e.degree, 'field': e.field,
            'start_date': _d(e.start_date), 'end_date': _d(e.end_date),
            'description': e.description, 'is_published': e.is_published,
        } for e in Education.objects.filter(owner=user)]
    if 'job_applications' in sections:
        data['job_applications'] = [{
            'company': j.company, 'position': j.position,
            'application_date': _d(j.application_date), 'job_url': j.job_url,
            'location': j.location, 'salary': j.salary, 'status': j.status,
            'interview_date': _d(j.interview_date),
            'follow_up_date': _d(j.follow_up_date), 'notes': j.notes,
        } for j in JobApplication.objects.filter(owner=user)]
    if 'freelance_clients' in sections:
        data['freelance_clients'] = [{
            'name': c.name, 'email': c.email, 'company': c.company,
            'notes': c.notes,
            'projects': [{
                'project_name': fp.project_name, 'service_type': fp.service_type,
                'budget': str(fp.budget), 'deadline': _d(fp.deadline),
                'status': fp.status, 'notes': fp.notes,
                'payments': [{'amount': str(pay.amount), 'date': _d(pay.date),
                              'method': pay.method, 'notes': pay.notes}
                             for pay in fp.payments.all()],
            } for fp in c.projects.prefetch_related('payments')],
        } for c in FreelanceClient.objects.filter(owner=user)]
    if 'project_ideas' in sections:
        data['project_ideas'] = [{
            'title': i.title, 'description': i.description, 'problem': i.problem,
            'features': i.features, 'technology_stack': i.technology_stack,
            'database_design': i.database_design, 'roadmap': i.roadmap,
            'learning_outcomes': i.learning_outcomes,
            'portfolio_value': i.portfolio_value, 'inputs': i.inputs or {},
            'is_saved': i.is_saved,
        } for i in ProjectIdea.objects.filter(owner=user)]
    if 'portfolio_settings' in sections:
        s = PortfolioSettings.load()
        data['portfolio_settings'] = {
            'name': s.name, 'title': s.title, 'tagline': s.tagline,
            'intro': s.intro, 'about': s.about, 'email_public': s.email_public,
            'github_url': s.github_url, 'linkedin_url': s.linkedin_url,
            'fiverr_url': s.fiverr_url, 'profile_image': _img(s.profile_image),
            'resume_text': s.resume_text,
        }
    counts = {k: (len(v) if isinstance(v, list) else 1) for k, v in data.items()}
    return {
        'app': APP_NAME,
        'schema_version': SCHEMA_VERSION,
        'exported_at': timezone.now().isoformat(),
        'counts': counts,
        'data': data,
    }


# ---------------------------------------------------------------- import
class BackupImportError(ValueError):
    pass


def _strip_sensitive(obj):
    if isinstance(obj, dict):
        return {k: _strip_sensitive(v) for k, v in obj.items()
                if k.lower() not in SENSITIVE_KEYS}
    if isinstance(obj, list):
        return [_strip_sensitive(v) for v in obj]
    return obj


def _require_str(row, field, section, idx, required=True, max_len=5000):
    v = row.get(field, '')
    if v is None:
        v = ''
    if not isinstance(v, str):
        raise BackupImportError(f'{section}[{idx}].{field} must be text.')
    if required and not v.strip():
        raise BackupImportError(f'{section}[{idx}].{field} is required.')
    if len(v) > max_len:
        raise BackupImportError(f'{section}[{idx}].{field} is too long.')
    return v


def _opt_date(row, field, section, idx):
    v = row.get(field)
    if v in (None, ''):
        return None
    if not isinstance(v, str):
        raise BackupImportError(f'{section}[{idx}].{field} must be a date string.')
    try:
        return date.fromisoformat(v[:10])
    except ValueError:
        raise BackupImportError(f'{section}[{idx}].{field} is not a valid date (YYYY-MM-DD).')


def _opt_bool(row, field, default=False):
    v = row.get(field, default)
    return v if isinstance(v, bool) else default


def _opt_int(row, field, section, idx, default=0, lo=0, hi=100000):
    v = row.get(field, default)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise BackupImportError(f'{section}[{idx}].{field} must be a number.')
    return max(lo, min(hi, int(v)))


def _choice(row, field, choices, section, idx, default):
    v = row.get(field, default)
    if v not in choices:
        raise BackupImportError(
            f'{section}[{idx}].{field} must be one of: {", ".join(choices)}.')
    return v


def _decimal(row, field, section, idx, default='0'):
    v = row.get(field, default)
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError):
        raise BackupImportError(f'{section}[{idx}].{field} must be a number.')


def _media_path(v):
    """Only accept safe media-relative image paths; drop anything else."""
    if not isinstance(v, str) or not v:
        return None
    if v.startswith(('/', 'http://', 'https://')) or '..' in v.split('/'):
        return None
    if not re.search(r'\.(png|jpe?g|gif|webp)$', v, re.I):
        return None
    return v[:300]


def validate_backup(payload):
    """Validate envelope + every row BEFORE anything is written."""
    if not isinstance(payload, dict):
        raise BackupImportError('Backup file must be a JSON object.')
    payload = _strip_sensitive(payload)
    if payload.get('app') not in (None, APP_NAME):
        raise BackupImportError('This JSON file is not a Unic Task Manager backup.')
    version = payload.get('schema_version')
    if version is not None and (not isinstance(version, int) or version > SCHEMA_VERSION):
        raise BackupImportError(f'Unsupported backup schema_version: {version!r}.')
    data = payload.get('data', payload)  # tolerate a bare data object
    if not isinstance(data, dict):
        raise BackupImportError('Backup "data" must be an object.')
    unknown = set(data) - set(SECTIONS)
    if unknown:
        raise BackupImportError(f'Unknown section(s): {", ".join(sorted(unknown))}.')
    if not data:
        raise BackupImportError('Backup contains no data sections.')
    for section, rows in data.items():
        if section == 'portfolio_settings':
            if not isinstance(rows, dict):
                raise BackupImportError('portfolio_settings must be an object.')
            continue
        if not isinstance(rows, list):
            raise BackupImportError(f'{section} must be a list.')
        if len(rows) > MAX_ROWS_PER_SECTION:
            raise BackupImportError(f'{section} has too many rows (max {MAX_ROWS_PER_SECTION}).')
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                raise BackupImportError(f'{section}[{i}] must be an object.')
    # Field-level validation (also builds cleaned rows used by the importer).
    cleaned = {}
    for section, rows in data.items():
        cleaned[section] = _clean_section(section, rows)
    return cleaned


def _clean_section(section, rows):
    if section == 'portfolio_settings':
        r = rows
        return {f: _require_str(r, f, section, 0, required=False)
                for f in ('name', 'title', 'tagline', 'intro', 'about',
                          'email_public', 'github_url', 'linkedin_url',
                          'fiverr_url', 'resume_text')} | {
                'profile_image': _media_path(r.get('profile_image'))}
    out = []
    for i, r in enumerate(rows):
        if section == 'projects':
            milestones = r.get('milestones') or []
            screenshots = r.get('screenshots') or []
            if not isinstance(milestones, list) or not isinstance(screenshots, list):
                raise BackupImportError(f'projects[{i}].milestones/screenshots must be lists.')
            out.append({
                'name': _require_str(r, 'name', section, i, max_len=200),
                'slug': _require_str(r, 'slug', section, i, required=False, max_len=200),
                'category': _require_str(r, 'category', section, i, required=False, max_len=100) or None,
                **{f: _require_str(r, f, section, i, required=False)
                   for f in ('description', 'overview', 'problem', 'objectives',
                             'solution', 'features', 'process', 'challenges',
                             'results', 'lessons', 'technologies',
                             'github_url', 'live_url')},
                'status': _choice(r, 'status', [c[0] for c in Project.STATUS], section, i, 'planned'),
                'visibility': _choice(r, 'visibility', [c[0] for c in Project.VIS], section, i, 'private'),
                'is_published': _opt_bool(r, 'is_published'),
                'is_case_study': _opt_bool(r, 'is_case_study'),
                'progress': _opt_int(r, 'progress', section, i, 0, 0, 100),
                'deadline': _opt_date(r, 'deadline', section, i),
                'image': _media_path(r.get('image')),
                'sort_order': _opt_int(r, 'sort_order', section, i, 0, -100000, 100000),
                'milestones': [{
                    'title': _require_str(m, 'title', 'milestones', j, max_len=200),
                    'description': _require_str(m, 'description', 'milestones', j, required=False),
                    'due_date': _opt_date(m, 'due_date', 'milestones', j),
                    'is_done': _opt_bool(m, 'is_done'),
                } for j, m in enumerate(milestones) if isinstance(m, dict)],
                'screenshots': [{'image': _media_path(s.get('image')),
                                 'caption': _require_str(s, 'caption', 'screenshots', j, required=False, max_len=200)}
                                for j, s in enumerate(screenshots) if isinstance(s, dict)],
            })
        elif section == 'tasks':
            out.append({
                'title': _require_str(r, 'title', section, i, max_len=200),
                'description': _require_str(r, 'description', section, i, required=False),
                'category': _require_str(r, 'category', section, i, required=False, max_len=100),
                'priority': _choice(r, 'priority', [c[0] for c in Task.PRIORITY], section, i, 'medium'),
                'status': _choice(r, 'status', [c[0] for c in Task.STATUS], section, i, 'pending'),
                'start_date': _opt_date(r, 'start_date', section, i),
                'deadline': _opt_date(r, 'deadline', section, i),
                'notes': _require_str(r, 'notes', section, i, required=False),
                'project_slug': _require_str(r, 'project_slug', section, i, required=False, max_len=200),
                'project_name': _require_str(r, 'project_name', section, i, required=False, max_len=200),
            })
        elif section == 'skills':
            slugs = r.get('related_project_slugs') or []
            if not isinstance(slugs, list) or not all(isinstance(x, str) for x in slugs):
                raise BackupImportError(f'skills[{i}].related_project_slugs must be a list of text.')
            out.append({
                'name': _require_str(r, 'name', section, i, max_len=100),
                'category': _require_str(r, 'category', section, i, required=False, max_len=100),
                'proficiency': _opt_int(r, 'proficiency', section, i, 50, 0, 100),
                'description': _require_str(r, 'description', section, i, required=False),
                'is_published': _opt_bool(r, 'is_published', True),
                'related_project_slugs': slugs,
            })
        elif section == 'experience':
            out.append({
                'company': _require_str(r, 'company', section, i, max_len=200),
                'position': _require_str(r, 'position', section, i, max_len=200),
                'start_date': _opt_date(r, 'start_date', section, i),
                'end_date': _opt_date(r, 'end_date', section, i),
                'is_current': _opt_bool(r, 'is_current'),
                'responsibilities': _require_str(r, 'responsibilities', section, i, required=False),
                'technologies': _require_str(r, 'technologies', section, i, required=False, max_len=300),
                'achievements': _require_str(r, 'achievements', section, i, required=False),
                'is_published': _opt_bool(r, 'is_published'),
            })
        elif section == 'education':
            out.append({
                'institution': _require_str(r, 'institution', section, i, max_len=200),
                'degree': _require_str(r, 'degree', section, i, max_len=200),
                'field': _require_str(r, 'field', section, i, required=False, max_len=200),
                'start_date': _opt_date(r, 'start_date', section, i),
                'end_date': _opt_date(r, 'end_date', section, i),
                'description': _require_str(r, 'description', section, i, required=False),
                'is_published': _opt_bool(r, 'is_published', True),
            })
        elif section == 'job_applications':
            out.append({
                'company': _require_str(r, 'company', section, i, max_len=200),
                'position': _require_str(r, 'position', section, i, max_len=200),
                'application_date': _opt_date(r, 'application_date', section, i),
                'job_url': _require_str(r, 'job_url', section, i, required=False),
                'location': _require_str(r, 'location', section, i, required=False, max_len=200),
                'salary': _require_str(r, 'salary', section, i, required=False, max_len=100),
                'status': _choice(r, 'status', [c[0] for c in JobApplication.STATUS], section, i, 'planned'),
                'interview_date': _opt_date(r, 'interview_date', section, i),
                'follow_up_date': _opt_date(r, 'follow_up_date', section, i),
                'notes': _require_str(r, 'notes', section, i, required=False),
            })
        elif section == 'freelance_clients':
            projects = r.get('projects') or []
            if not isinstance(projects, list):
                raise BackupImportError(f'freelance_clients[{i}].projects must be a list.')
            cleaned_projects = []
            for j, fp in enumerate(projects):
                if not isinstance(fp, dict):
                    raise BackupImportError(f'freelance_clients[{i}].projects[{j}] must be an object.')
                payments = fp.get('payments') or []
                if not isinstance(payments, list):
                    raise BackupImportError(f'freelance_clients[{i}].projects[{j}].payments must be a list.')
                cleaned_projects.append({
                    'project_name': _require_str(fp, 'project_name', 'freelance_projects', j, max_len=200),
                    'service_type': _require_str(fp, 'service_type', 'freelance_projects', j, required=False, max_len=200),
                    'budget': _decimal(fp, 'budget', 'freelance_projects', j),
                    'deadline': _opt_date(fp, 'deadline', 'freelance_projects', j),
                    'status': _choice(fp, 'status', [c[0] for c in FreelanceProject.STATUS], 'freelance_projects', j, 'pending'),
                    'notes': _require_str(fp, 'notes', 'freelance_projects', j, required=False),
                    'payments': [{
                        'amount': _decimal(p, 'amount', 'payments', k),
                        'date': _opt_date(p, 'date', 'payments', k) or timezone.localdate(),
                        'method': _require_str(p, 'method', 'payments', k, required=False, max_len=100),
                        'notes': _require_str(p, 'notes', 'payments', k, required=False),
                    } for k, p in enumerate(payments) if isinstance(p, dict)],
                })
            out.append({
                'name': _require_str(r, 'name', section, i, max_len=200),
                'email': _require_str(r, 'email', section, i, required=False, max_len=254),
                'company': _require_str(r, 'company', section, i, required=False, max_len=200),
                'notes': _require_str(r, 'notes', section, i, required=False),
                'projects': cleaned_projects,
            })
        elif section == 'project_ideas':
            inputs = r.get('inputs') or {}
            if not isinstance(inputs, dict):
                raise BackupImportError(f'project_ideas[{i}].inputs must be an object.')
            out.append({
                'title': _require_str(r, 'title', section, i, max_len=300),
                **{f: _require_str(r, f, section, i, required=False)
                   for f in ('description', 'problem', 'features', 'technology_stack',
                             'database_design', 'roadmap', 'learning_outcomes',
                             'portfolio_value')},
                'inputs': _strip_sensitive(inputs),
                'is_saved': _opt_bool(r, 'is_saved', True),
            })
    return out


def import_backup(user, payload, mode='skip'):
    """Import a validated backup. mode: 'skip' duplicates or 'update' them.

    Returns {section: {'created': n, 'updated': n, 'skipped': n}}.
    Raises BackupImportError before writing anything if invalid.
    """
    if mode not in ('skip', 'update'):
        raise BackupImportError('Import mode must be "skip" or "update".')
    data = validate_backup(payload)  # full validation first: all-or-nothing
    report = {}

    def bump(section, kind):
        report.setdefault(section, {'created': 0, 'updated': 0, 'skipped': 0})[kind] += 1

    with transaction.atomic():
        # Projects first so tasks/skills can link to them.
        for row in data.get('projects', []):
            category = None
            if row['category']:
                category, _ = ProjectCategory.objects.get_or_create(name=row['category'])
            existing = (Project.objects.filter(owner=user, slug=row['slug']).first()
                        if row['slug'] else None) or \
                       Project.objects.filter(owner=user, name__iexact=row['name']).first()
            fields = {k: row[k] for k in (
                'name', 'description', 'overview', 'problem', 'objectives',
                'solution', 'features', 'process', 'challenges', 'results',
                'lessons', 'technologies', 'status', 'visibility',
                'is_published', 'is_case_study', 'progress', 'deadline',
                'github_url', 'live_url', 'sort_order')}
            fields['category'] = category
            if existing and mode == 'skip':
                bump('projects', 'skipped'); continue
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
                if row['image']:
                    existing.image = row['image']
                existing.save(); project = existing; bump('projects', 'updated')
            else:
                project = Project(owner=user, **fields)
                if row['slug'] and not Project.objects.filter(slug=row['slug']).exists():
                    project.slug = row['slug']
                if row['image']:
                    project.image = row['image']
                project.save(); bump('projects', 'created')
            for m in row['milestones']:
                if not project.milestones.filter(title__iexact=m['title']).exists():
                    project.milestones.create(**m)
            for s in row['screenshots']:
                if s['image'] and not project.images.filter(image=s['image']).exists():
                    project.images.create(image=s['image'], caption=s['caption'])

        for row in data.get('tasks', []):
            existing = Task.objects.filter(
                owner=user, title__iexact=row['title'], deadline=row['deadline']).first()
            project = None
            if row['project_slug']:
                project = Project.objects.filter(owner=user, slug=row['project_slug']).first()
            if not project and row['project_name']:
                project = Project.objects.filter(owner=user, name__iexact=row['project_name']).first()
            fields = {k: row[k] for k in ('title', 'description', 'category',
                      'priority', 'status', 'start_date', 'deadline', 'notes')}
            fields['project'] = project
            if existing and mode == 'skip':
                bump('tasks', 'skipped'); continue
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
                existing.save(); bump('tasks', 'updated')
            else:
                Task.objects.create(owner=user, **fields); bump('tasks', 'created')

        for row in data.get('skills', []):
            existing = Skill.objects.filter(owner=user, name__iexact=row['name']).first()
            fields = {k: row[k] for k in ('name', 'category', 'proficiency',
                      'description', 'is_published')}
            if existing and mode == 'skip':
                bump('skills', 'skipped'); continue
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
                existing.save(); skill = existing; bump('skills', 'updated')
            else:
                skill = Skill.objects.create(owner=user, **fields); bump('skills', 'created')
            related = Project.objects.filter(owner=user, slug__in=row['related_project_slugs'])
            if related:
                skill.related_projects.set(related)

        for row in data.get('experience', []):
            existing = Experience.objects.filter(
                owner=user, company__iexact=row['company'],
                position__iexact=row['position'], start_date=row['start_date']).first()
            if existing and mode == 'skip':
                bump('experience', 'skipped'); continue
            if existing:
                for k, v in row.items():
                    setattr(existing, k, v)
                existing.save(); bump('experience', 'updated')
            else:
                Experience.objects.create(owner=user, **row); bump('experience', 'created')

        for row in data.get('education', []):
            existing = Education.objects.filter(
                owner=user, institution__iexact=row['institution'],
                degree__iexact=row['degree']).first()
            if existing and mode == 'skip':
                bump('education', 'skipped'); continue
            if existing:
                for k, v in row.items():
                    setattr(existing, k, v)
                existing.save(); bump('education', 'updated')
            else:
                Education.objects.create(owner=user, **row); bump('education', 'created')

        for row in data.get('job_applications', []):
            existing = JobApplication.objects.filter(
                owner=user, company__iexact=row['company'],
                position__iexact=row['position'],
                application_date=row['application_date']).first()
            if existing and mode == 'skip':
                bump('job_applications', 'skipped'); continue
            if existing:
                for k, v in row.items():
                    setattr(existing, k, v)
                existing.save(); bump('job_applications', 'updated')
            else:
                JobApplication.objects.create(owner=user, **row)
                bump('job_applications', 'created')

        for row in data.get('freelance_clients', []):
            projects = row.pop('projects')
            existing = FreelanceClient.objects.filter(owner=user, name__iexact=row['name']).first()
            if existing and mode == 'skip':
                bump('freelance_clients', 'skipped'); continue
            if existing:
                for k, v in row.items():
                    setattr(existing, k, v)
                existing.save(); client = existing; bump('freelance_clients', 'updated')
            else:
                client = FreelanceClient.objects.create(owner=user, **row)
                bump('freelance_clients', 'created')
            for fp_row in projects:
                payments = fp_row.pop('payments')
                fp = FreelanceProject.objects.filter(
                    owner=user, client=client,
                    project_name__iexact=fp_row['project_name']).first()
                if fp and mode == 'update':
                    for k, v in fp_row.items():
                        setattr(fp, k, v)
                    fp.save()
                elif not fp:
                    fp = FreelanceProject.objects.create(owner=user, client=client, **fp_row)
                for pay in payments:
                    if not Payment.objects.filter(
                            owner=user, freelance_project=fp, amount=pay['amount'],
                            date=pay['date'], method=pay['method']).exists():
                        Payment.objects.create(owner=user, freelance_project=fp, **pay)

        for row in data.get('project_ideas', []):
            existing = ProjectIdea.objects.filter(owner=user, title__iexact=row['title']).first()
            if existing and mode == 'skip':
                bump('project_ideas', 'skipped'); continue
            if existing:
                for k, v in row.items():
                    setattr(existing, k, v)
                existing.save(); bump('project_ideas', 'updated')
            else:
                ProjectIdea.objects.create(owner=user, **row); bump('project_ideas', 'created')

        if 'portfolio_settings' in data:
            row = data['portfolio_settings']
            s = PortfolioSettings.load()
            image = row.pop('profile_image', None)
            for k, v in row.items():
                if v:
                    setattr(s, k, v)
            if image:
                s.profile_image = image
            s.save(); bump('portfolio_settings', 'updated')
    return report
