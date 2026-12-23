"""Local rule-based AI. Optional external API via AI_API_KEY/AI_API_URL env;
if not configured or it fails, local engine is used. Never invents facts."""
import json, urllib.request
from django.conf import settings
from django.utils import timezone

def _external(prompt):
    if not (settings.AI_API_KEY and settings.AI_API_URL): return None
    try:
        req=urllib.request.Request(settings.AI_API_URL,data=json.dumps({'prompt':prompt}).encode(),
            headers={'Content-Type':'application/json','Authorization':f'Bearer {settings.AI_API_KEY}'})
        with urllib.request.urlopen(req,timeout=15) as r:
            data=json.loads(r.read().decode())
        return data.get('text') or data.get('content')
    except Exception:
        return None

def generate_idea(d):
    tech=d.get('technology','Django'); cat=d.get('category','Web Development')
    interest=d.get('interest','dashboards'); goal=d.get('career_goal','Data Analyst')
    title=f"{interest.title()} {cat} Tracker with {tech}"
    return {
      'title':title,
      'description':f"A {d.get('difficulty','medium')} {cat} project for a {d.get('skill_level','beginner')} learner, built with {tech} in {d.get('available_time','2 weeks')}, focused on {interest}.",
      'problem':f"People interested in {interest} need one place to record data, see progress, and make decisions.",
      'features':"Dashboard with KPI cards\nCreate/edit/delete records with forms\nSearch, filter and sort\nCharts from real data\nExport to CSV/Excel\nLogin-protected private area",
      'technology_stack':f"{tech}, HTML, CSS, JavaScript, SQLite/PostgreSQL, Chart.js",
      'database_design':"User 1-N Record; Category 1-N Record; Record has title, status, dates, notes, timestamps.",
      'roadmap':"1. Plan models and pages\n2. Build CRUD forms\n3. Add dashboard and charts\n4. Add login and privacy checks\n5. Test, polish, deploy",
      'learning_outcomes':f"Forms, database design, authentication, analytics charts, and presenting work for a {goal} role.",
      'portfolio_value':"Shows end-to-end building: data entry, storage, analysis, and a clean public presentation.",
      'inputs':d}

def assistant_draft(kind, info, project=None):
    ext=_external(f"{kind}: {info}")
    if ext: return ext
    name=project.name if project else 'this project'
    base=(info or '').strip()
    templates={
     'description':f"{name}\n\n{base}\n\nBuilt and documented by the owner. Details above are owner-provided; review before publishing.",
     'case_study':f"Case Study: {name}\n\nProblem and context (owner-provided):\n{base}\n\nApproach:\n- Planned the data and pages\n- Built the solution step by step\n- Tested the result\n\nResults: add only real, measured results before publishing.",
     'improve':f"Improved draft (owner review required):\n\n{base}\n\nTip: add the tool used, what was built, and one real outcome if you have it.",
     'features':f"Suggested features for {name}, based on your notes:\n{base}\n\n- Search and filters\n- Export\n- Progress tracking\n- Clear empty states",
     'roadmap':f"Roadmap for {name}:\n1. Confirm scope from your notes: {base}\n2. Build core pages and forms\n3. Add analytics\n4. Test and publish",
     'skills':f"Skills to strengthen next, based on your notes:\n{base}\n\nPick one, build a small project with it, then add it to your Skills page.",
     'improvements':f"Improvement suggestions for {name}:\n{base}\n\n- Add screenshots\n- Write problem/solution clearly\n- Link GitHub and live demo if available",
    }
    return templates.get(kind,base)

def insights(user):
    from .models import Task, Project, JobApplication
    today=timezone.localdate(); out=[]
    tasks=Task.objects.filter(owner=user)
    overdue=tasks.filter(deadline__lt=today).exclude(status__in=['completed','cancelled'])
    if overdue.exists():
        out.append({'title':'Overdue tasks','explanation':f"{overdue.count()} task(s) are past deadline.",'data':', '.join(overdue.values_list('title',flat=True)[:5]),'recommendation':'Finish, reschedule, or cancel the oldest overdue task first.'})
    total=tasks.count(); done=tasks.filter(status='completed').count()
    rate=round(done*100/total) if total else 0
    out.append({'title':'Productivity','explanation':f"Task completion rate is {rate}%.",'data':f"{done} of {total} tasks completed.",'recommendation':'Keep tasks small and set deadlines you can meet.' if rate<70 else 'Good pace. Plan the next project milestone.'})
    urgent=tasks.filter(priority='urgent').exclude(status__in=['completed','cancelled'])
    if urgent.exists():
        out.append({'title':'Urgent workload','explanation':f"{urgent.count()} urgent task(s) open.",'data':', '.join(urgent.values_list('title',flat=True)[:5]),'recommendation':'Do urgent tasks before starting new work.'})
    inprog=Project.objects.filter(owner=user,status='in_progress')
    if inprog.exists():
        out.append({'title':'Projects in progress','explanation':f"{inprog.count()} project(s) in progress.",'data':', '.join(f"{p.name} ({p.progress}%)" for p in inprog[:5]),'recommendation':'Update progress and milestones so your public journey stays accurate.'})
    jobs=JobApplication.objects.filter(owner=user)
    follow=jobs.filter(follow_up_date__lte=today).exclude(status__in=['rejected','withdrawn','offer'])
    if follow.exists():
        out.append({'title':'Job follow-ups due','explanation':f"{follow.count()} application(s) need follow-up.",'data':', '.join(follow.values_list('company',flat=True)[:5]),'recommendation':'Send a short polite follow-up today.'})
    if not out:
        out.append({'title':'Getting started','explanation':'No data yet.','data':'0 records','recommendation':'Add a task or project to see insights.'})
    return out
