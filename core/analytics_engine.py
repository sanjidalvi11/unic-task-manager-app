"""Analytics computation for Unic Task Manager.

Uses Pandas/NumPy when available (spec stack), with an identical pure-Python
fallback so the app and tests run without them. All numbers come from saved
database rows; filters (date range, project category, project status) are
applied server-side to KPIs and charts.
"""
from collections import Counter
from datetime import date

from django.db.models import Count, Sum
from django.utils import timezone

from .models import FreelanceClient, JobApplication, Payment, Project, Task

try:  # spec stack: real use when installed, graceful fallback otherwise
    import numpy as np
    import pandas as pd
    HAS_PANDAS = True
except Exception:  # pragma: no cover - exercised only without pandas
    np = pd = None
    HAS_PANDAS = False


def parse_filters(params):
    """Return {'date_from': date|None, 'date_to': date|None,
    'category': slug, 'status': str} from GET params (invalid = ignored)."""
    def _date(key):
        v = (params.get(key) or '').strip()
        try:
            return date.fromisoformat(v) if v else None
        except ValueError:
            return None
    status = (params.get('status') or '').strip()
    if status not in dict(Project.STATUS):
        status = ''
    return {'date_from': _date('date_from'), 'date_to': _date('date_to'),
            'category': (params.get('category') or '').strip(),
            'status': status}


def _filtered(user, filters):
    projects = Project.objects.filter(owner=user)
    tasks = Task.objects.filter(owner=user)
    jobs = JobApplication.objects.filter(owner=user)
    payments = Payment.objects.filter(owner=user)
    if filters:
        if filters.get('category'):
            projects = projects.filter(category__slug=filters['category'])
            tasks = tasks.filter(project__category__slug=filters['category'])
        if filters.get('status'):
            projects = projects.filter(status=filters['status'])
        if filters.get('date_from'):
            d = filters['date_from']
            projects = projects.filter(created_at__date__gte=d)
            tasks = tasks.filter(created_at__date__gte=d)
            jobs = jobs.filter(application_date__gte=d)
            payments = payments.filter(date__gte=d)
        if filters.get('date_to'):
            d = filters['date_to']
            projects = projects.filter(created_at__date__lte=d)
            tasks = tasks.filter(created_at__date__lte=d)
            jobs = jobs.filter(application_date__lte=d)
            payments = payments.filter(date__lte=d)
    return projects, tasks, jobs, payments


def _mean(values):
    if not values:
        return 0
    if HAS_PANDAS:
        return float(np.mean(np.array(values, dtype=float)))
    return sum(values) / len(values)


def _monthly_counts(datetimes):
    """{'YYYY-MM': count} via pandas resample when available."""
    stamps = [d for d in datetimes if d]
    if not stamps:
        return {}
    if HAS_PANDAS:
        series = pd.Series(pd.to_datetime(stamps))
        grouped = series.dt.strftime('%Y-%m').value_counts().sort_index()
        return {str(k): int(v) for k, v in grouped.items()}
    return dict(sorted(Counter(d.strftime('%Y-%m') for d in stamps).items()))


def kpis(user, filters=None):
    projects, tasks, jobs, payments = _filtered(user, filters)
    total_t = tasks.count()
    done = tasks.filter(status='completed').count()
    progress_values = list(projects.values_list('progress', flat=True))
    return {
        'total_projects': projects.count(),
        'completed_projects': projects.filter(status='completed').count(),
        'in_progress': projects.filter(status='in_progress').count(),
        'planned': projects.filter(status='planned').count(),
        'total_tasks': total_t, 'completed_tasks': done,
        'pending_tasks': tasks.exclude(status__in=['completed', 'cancelled']).count(),
        'overdue': tasks.filter(deadline__lt=timezone.localdate())
                        .exclude(status__in=['completed', 'cancelled']).count(),
        'jobs': jobs.count(),
        'interviews': jobs.filter(status='interview').count(),
        'offers': jobs.filter(status='offer').count(),
        'rejections': jobs.filter(status='rejected').count(),
        'clients': FreelanceClient.objects.filter(owner=user).count(),
        'completion_rate': round(done * 100 / total_t) if total_t else 0,
        'avg_progress': round(_mean(progress_values)),
        'income': payments.aggregate(s=Sum('amount'))['s'] or 0,
        'using_pandas': HAS_PANDAS,
    }


def chart_data(user, filters=None):
    projects, tasks, jobs, payments = _filtered(user, filters)
    months = _monthly_counts(
        tasks.filter(status='completed', completed_at__isnull=False)
             .values_list('completed_at', flat=True))
    # Average project progress by creation month (pandas groupby if present).
    rows = list(projects.values_list('created_at', 'progress'))
    if HAS_PANDAS and rows:
        frame = pd.DataFrame(rows, columns=['created_at', 'progress'])
        frame['month'] = pd.to_datetime(frame['created_at']).dt.strftime('%Y-%m')
        grouped = frame.groupby('month')['progress'].mean().sort_index()
        prog_labels = [str(k) for k in grouped.index]
        prog_data = [round(float(v)) for v in grouped.values]
    else:
        buckets = {}
        for created, progress in rows:
            buckets.setdefault(created.strftime('%Y-%m'), []).append(progress)
        prog_labels = sorted(buckets)
        prog_data = [round(_mean(buckets[k])) for k in prog_labels]
    funnel_order = ['planned', 'applied', 'under_review', 'interview', 'offer']
    cat_rows = list(projects.values('category__name').annotate(n=Count('id')))
    status_rows = list(projects.values('status').annotate(n=Count('id')))
    job_rows = list(jobs.values('status').annotate(n=Count('id')))
    return {
        'progress_line': {'labels': prog_labels, 'data': prog_data},
        'tasks_column': {'labels': ['Completed', 'Pending'],
                         'data': [tasks.filter(status='completed').count(),
                                  tasks.exclude(status__in=['completed', 'cancelled']).count()]},
        'category_pie': {'labels': [r['category__name'] or 'Uncategorized' for r in cat_rows],
                         'data': [r['n'] for r in cat_rows]},
        'status_donut': {'labels': [r['status'] for r in status_rows],
                         'data': [r['n'] for r in status_rows]},
        'job_bar': {'labels': [r['status'] for r in job_rows],
                    'data': [r['n'] for r in job_rows]},
        'monthly_line': {'labels': list(months), 'data': list(months.values())},
        'funnel': {'labels': funnel_order,
                   'data': [jobs.filter(status__in=funnel_order[i:]).count()
                            for i in range(len(funnel_order))]},
        'timeline': [{'name': p.name, 'date': p.created_at.strftime('%Y-%m-%d'),
                      'status': p.status, 'progress': p.progress}
                     for p in projects.order_by('created_at')],
    }
