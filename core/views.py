import csv, hashlib, json, secrets
from collections import Counter
from datetime import timedelta
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from django.core.mail import send_mail
from django.db.models import Q, Sum, Count
from django.http import HttpResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import *
from .forms import *
from . import ai, backup as backup_module
from .analytics_engine import parse_filters, kpis as engine_kpis, chart_data as engine_chart_data
from .resume_pdf import resume_lines, build_pdf

User=get_user_model()
def public_projects():
    return Project.objects.filter(is_published=True,visibility__in=['public','featured']).select_related('category')
def log(user,action):
    ActivityLog.objects.create(user=user if getattr(user,'is_authenticated',False) else None,action=action)

# ---------- Public ----------
def home(request):
    return render(request,'core/home.html',{
      'featured':public_projects().filter(visibility='featured')[:6] or public_projects()[:6],
      'skills':Skill.objects.filter(is_published=True)[:12],
      'journey':public_projects().order_by('-updated_at')[:4],
      'experiences':Experience.objects.filter(is_published=True)[:3],
      'achievements':Achievement.objects.filter(is_published=True)[:6]})
def portfolio(request,mode='all'):
    qs=public_projects()
    if mode=='featured': qs=qs.filter(visibility='featured')
    if mode=='case': qs=qs.filter(is_case_study=True)
    q=request.GET.get('q',''); cat=request.GET.get('category',''); status=request.GET.get('status',''); sort=request.GET.get('sort','new')
    if q: qs=qs.filter(Q(name__icontains=q)|Q(description__icontains=q)|Q(technologies__icontains=q))
    if cat: qs=qs.filter(category__slug=cat)
    if status: qs=qs.filter(status=status)
    qs=qs.order_by({'new':'-created_at','old':'created_at','progress':'-progress','name':'name'}.get(sort,'-created_at'))
    return render(request,'core/portfolio.html',{'projects':qs,'categories':ProjectCategory.objects.all(),'mode':mode,'q':q})
def project_detail(request,slug):
    p=get_object_or_404(public_projects(),slug=slug)
    return render(request,'core/project_detail.html',{'p':p})
def experience_page(request):
    return render(request,'core/experience.html',{'experiences':Experience.objects.filter(is_published=True),
      'education':Education.objects.filter(is_published=True),'achievements':Achievement.objects.filter(is_published=True)})
def skills_page(request):
    return render(request,'core/skills.html',{'skills':Skill.objects.filter(is_published=True).prefetch_related('related_projects')})
def journey(request,mode=None):
    qs=public_projects()
    groups={'completed':qs.filter(status='completed'),'in_progress':qs.filter(status='in_progress'),'planned':qs.filter(status='planned')}
    if mode: groups={mode:groups.get(mode,qs.none())}
    return render(request,'core/journey.html',{'groups':groups,'mode':mode})
def public_analytics(request):
    qs=public_projects()
    data={'total':qs.count(),'completed':qs.filter(status='completed').count(),
          'in_progress':qs.filter(status='in_progress').count(),'planned':qs.filter(status='planned').count(),
          'skills':Skill.objects.filter(is_published=True).count(),
          'by_category':list(qs.values('category__name').annotate(n=Count('id'))),
          'by_status':list(qs.values('status').annotate(n=Count('id')))}
    return render(request,'core/public_analytics.html',{'data':data,'chart':json.dumps(data)})
def contact(request):
    form=ContactForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        form.save(); messages.success(request,'Message sent. Thank you!'); return redirect('contact')
    return render(request,'core/contact.html',{'form':form})
def resume(request):
    s=PortfolioSettings.load()
    skills=list(Skill.objects.filter(is_published=True).values_list('name',flat=True))
    projects=list(public_projects())
    education=list(Education.objects.filter(is_published=True))
    experiences=list(Experience.objects.filter(is_published=True))
    lines=resume_lines(s,skills,projects,education,experiences)
    if request.GET.get('format')=='txt':
        r=HttpResponse('\n'.join(lines),content_type='text/plain')
        r['Content-Disposition']='attachment; filename="Sanjid_Alvi_Resume.txt"'; return r
    r=HttpResponse(build_pdf(lines),content_type='application/pdf')
    r['Content-Disposition']='attachment; filename="Sanjid_Alvi_Resume.pdf"'; return r

# ---------- Auth: approved-email OTP + single session ----------
def login_view(request):
    if request.user.is_authenticated: return redirect('dashboard')
    form=EmailOTPForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        email=form.cleaned_data['email'].strip().lower()
        # Same response whether approved or not: do not reveal the approved email.
        if email==settings.OWNER_EMAIL:
            recent=OTPCode.objects.filter(email=email,created_at__gte=timezone.now()-timedelta(minutes=15)).count()
            if recent>=3:
                messages.error(request,'Too many codes requested. Wait 15 minutes and try again.')
                return render(request,'registration/login.html',{'form':form})
            code=f"{secrets.randbelow(1000000):06d}"
            OTPCode.objects.create(email=email,code_hash=make_password(code),expires_at=timezone.now()+timedelta(minutes=10))
            send_mail('Your Unic Task Manager login code',f'Your 6-digit code is {code}. It expires in 10 minutes. Do not share it.',
                      settings.DEFAULT_FROM_EMAIL,[email],fail_silently=False)
            request.session['otp_email']=email
        else:
            request.session['otp_email']=email
        messages.info(request,'If this email is approved, a 6-digit code has been sent.')
        return redirect('otp_verify')
    return render(request,'registration/login.html',{'form':form})

def otp_verify(request):
    email=request.session.get('otp_email')
    if not email: return redirect('login')
    form=OTPVerifyForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        otp=OTPCode.objects.filter(email=email,is_used=False).order_by('-created_at').first()
        ok=False
        if otp and otp.attempts<5 and otp.expires_at>timezone.now():
            if check_password(form.cleaned_data['code'],otp.code_hash): ok=True
            else:
                otp.attempts+=1; otp.save(update_fields=['attempts'])
        if not ok:
            messages.error(request,'Invalid or expired code.')
            return render(request,'registration/otp.html',{'form':form})
        otp.is_used=True; otp.save(update_fields=['is_used'])
        user,_=User.objects.get_or_create(email=email,defaults={'username':email.split('@')[0],'is_staff':True})
        if not user.is_staff:
            user.is_staff=True; user.save(update_fields=['is_staff'])
        # Single active session: block a second login while one is active.
        active=ActiveSession.objects.filter(user=user).first()
        if active and not active.is_expired() and active.session_key!=request.session.session_key:
            messages.error(request,'Already logged in on another device/browser. Log out there first.')
            return redirect('login')
        login(request,user)
        if not request.session.session_key: request.session.create()
        ActiveSession.objects.update_or_create(user=user,defaults={'session_key':request.session.session_key,'last_seen':timezone.now()})
        request.session.pop('otp_email',None); log(user,'Login via OTP')
        messages.success(request,'Welcome back, Sanjid!')
        return redirect('dashboard')
    return render(request,'registration/otp.html',{'form':form})

def logout_view(request):
    if request.user.is_authenticated:
        ActiveSession.objects.filter(user=request.user,session_key=request.session.session_key).delete()
        log(request.user,'Logout')
    logout(request); messages.success(request,'Logged out.'); return redirect('home')

# ---------- Private helpers ----------
def own_qs(model,user):
    return model.objects.filter(owner=user)
def crud_list(request,model,template,extra=None,search_fields=('title',)):
    qs=own_qs(model,request.user)
    q=request.GET.get('q',''); status=request.GET.get('status','')
    if q:
        cond=Q()
        for f in search_fields: cond|=Q(**{f'{f}__icontains':q})
        qs=qs.filter(cond)
    if status and 'status' in [f.name for f in model._meta.fields]: qs=qs.filter(status=status)
    ctx={'items':qs,'q':q}; ctx.update(extra or {})
    return render(request,template,ctx)
def crud_form(request,model,form_class,redirect_name,pk=None,template='core/form.html',title=''):
    obj=get_object_or_404(own_qs(model,request.user),pk=pk) if pk else None
    form=form_class(request.POST or None,request.FILES or None,instance=obj)
    # Limit related project/client choices to owner's own records (privacy).
    for fname in ('project','client','freelance_project'):
        if fname in form.fields:
            form.fields[fname].queryset=form.fields[fname].queryset.filter(owner=request.user)
    if 'related_projects' in form.fields:
        form.fields['related_projects'].queryset=Project.objects.filter(owner=request.user)
    if request.method=='POST' and form.is_valid():
        obj=form.save(commit=False); obj.owner=request.user; obj.save(); form.save_m2m()
        log(request.user,f"Saved {model.__name__}: {obj}")
        messages.success(request,'Saved.'); return redirect(redirect_name)
    return render(request,template,{'form':form,'title':title or f"{'Edit' if pk else 'Add'} {model.__name__}"})
@require_POST
@login_required
def crud_delete(request,model,redirect_name,pk):
    get_object_or_404(own_qs(model,request.user),pk=pk).delete()
    messages.success(request,'Deleted.'); return redirect(redirect_name)

@login_required
def dashboard(request):
    u=request.user; today=timezone.localdate()
    tasks=own_qs(Task,u); projects=own_qs(Project,u); jobs=own_qs(JobApplication,u)
    filters=parse_filters(request.GET)
    ctx={'kpi':kpis(u,filters),'filters':filters,'categories':ProjectCategory.objects.all(),'recent_tasks':tasks.order_by('-created_at')[:5],
      'current_projects':projects.filter(status='in_progress')[:5],
      'deadlines':tasks.filter(deadline__gte=today).exclude(status__in=['completed','cancelled']).order_by('deadline')[:5],
      'jobs':jobs.order_by('-created_at')[:5],'insights':ai.insights(u)[:3],
      'chart':json.dumps(chart_data(u,filters))}
    return render(request,'core/dashboard.html',ctx)

def kpis(u,filters=None):
    return engine_kpis(u,filters)
def chart_data(u,filters=None):
    return engine_chart_data(u,filters)

@login_required
def analytics(request):
    u=request.user; filters=parse_filters(request.GET)
    return render(request,'core/analytics.html',{'kpi':kpis(u,filters),'chart':json.dumps(chart_data(u,filters)),'insights':ai.insights(u),
      'categories':ProjectCategory.objects.all(),'filters':filters})
@login_required
def reports(request):
    return render(request,'core/reports.html',{'kpi':kpis(request.user),
      'backup_sections':backup_module.SECTIONS,'import_form':JSONImportForm()})
@login_required
def backup_export(request):
    section=request.GET.get('section') or None
    if section and section not in backup_module.SECTIONS: raise Http404
    payload=backup_module.export_data(request.user,section=section)
    name=f"unic-backup-{section}.json" if section else "unic-backup-full.json"
    r=HttpResponse(json.dumps(payload,indent=2,ensure_ascii=False),content_type='application/json')
    r['Content-Disposition']=f'attachment; filename="{name}"'
    log(request.user,f"JSON backup exported ({section or 'full'})")
    return r
@login_required
def backup_import(request):
    if request.method!='POST': return redirect('reports')
    form=JSONImportForm(request.POST,request.FILES)
    if not form.is_valid():
        for errors in form.errors.values():
            for e in errors: messages.error(request,e)
        return redirect('reports')
    raw=form.cleaned_data['file'].read()
    if len(raw)>backup_module.MAX_IMPORT_BYTES:
        messages.error(request,'Backup file is too large (max 5 MB). Nothing imported.')
        return redirect('reports')
    try:
        payload=json.loads(raw.decode('utf-8'))
    except Exception:
        messages.error(request,'Invalid JSON file. Nothing imported.')
        return redirect('reports')
    try:
        report=backup_module.import_backup(request.user,payload,mode=form.cleaned_data['mode'])
    except backup_module.BackupImportError as exc:
        messages.error(request,f'Import failed: {exc} Nothing imported.')
        return redirect('reports')
    summary='; '.join(f"{sec}: {c['created']} created, {c['updated']} updated, {c['skipped']} skipped"
                       for sec,c in report.items()) or 'No records.'
    log(request.user,f"JSON backup imported ({form.cleaned_data['mode']}): {summary}")
    messages.success(request,f'Backup restored. {summary}')
    return redirect('reports')
@login_required
def export_csv(request,kind):
    models={'tasks':Task,'projects':Project,'jobs':JobApplication,'clients':FreelanceClient,'payments':Payment}
    model=models.get(kind)
    if not model: raise Http404
    qs=own_qs(model,request.user)
    fields=[f.name for f in model._meta.fields if f.name not in ('owner',)]
    r=HttpResponse(content_type='text/csv'); r['Content-Disposition']=f'attachment; filename="{kind}.csv"'
    w=csv.writer(r); w.writerow(fields)
    for obj in qs: w.writerow([getattr(obj,f) for f in fields])
    return r
@login_required
def export_excel(request,kind):
    # Optional Excel export; falls back to CSV if openpyxl/pandas unavailable.
    try:
        import openpyxl
    except Exception:
        return export_csv(request,kind)
    models={'tasks':Task,'projects':Project,'jobs':JobApplication,'clients':FreelanceClient,'payments':Payment}
    model=models.get(kind)
    if not model: raise Http404
    fields=[f.name for f in model._meta.fields if f.name!='owner']
    wb=openpyxl.Workbook(); ws=wb.active; ws.append(fields)
    for obj in own_qs(model,request.user): ws.append([str(getattr(obj,f)) for f in fields])
    r=HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    r['Content-Disposition']=f'attachment; filename="{kind}.xlsx"'; wb.save(r); return r

# Projects private
@login_required
def my_projects(request): return crud_list(request,Project,'core/my_projects.html',search_fields=('name','description'))
@login_required
def project_create(request): return crud_form(request,Project,ProjectForm,'my_projects')
@login_required
def project_edit(request,pk): return crud_form(request,Project,ProjectForm,'my_projects',pk)
@login_required
def project_preview(request,pk):
    p=get_object_or_404(own_qs(Project,request.user),pk=pk)
    return render(request,'core/project_detail.html',{'p':p,'preview':True})
@require_POST
@login_required
def project_publish(request,pk):
    p=get_object_or_404(own_qs(Project,request.user),pk=pk)
    p.is_published=not p.is_published
    if p.is_published and p.visibility=='private': p.visibility='public'
    p.save(); messages.success(request,'Published.' if p.is_published else 'Unpublished.')
    return redirect('my_projects')
@login_required
def milestone_add(request,pk):
    p=get_object_or_404(own_qs(Project,request.user),pk=pk)
    form=MilestoneForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        m=form.save(commit=False); m.project=p; m.save(); return redirect('my_projects')
    return render(request,'core/form.html',{'form':form,'title':f'Add milestone: {p.name}'})
@login_required
def screenshot_add(request,pk):
    p=get_object_or_404(own_qs(Project,request.user),pk=pk)
    form=ProjectImageForm(request.POST or None,request.FILES or None)
    if request.method=='POST' and form.is_valid():
        im=form.save(commit=False); im.project=p; im.save(); return redirect('my_projects')
    return render(request,'core/form.html',{'form':form,'title':f'Add screenshot: {p.name}'})

# Tasks
@login_required
def my_tasks(request):
    extra={'overdue_count':own_qs(Task,request.user).filter(deadline__lt=timezone.localdate()).exclude(status__in=['completed','cancelled']).count()}
    return crud_list(request,Task,'core/my_tasks.html',extra,search_fields=('title','description','category'))
@login_required
def task_create(request): return crud_form(request,Task,TaskForm,'my_tasks')
@login_required
def task_edit(request,pk): return crud_form(request,Task,TaskForm,'my_tasks',pk)
@require_POST
@login_required
def task_complete(request,pk):
    t=get_object_or_404(own_qs(Task,request.user),pk=pk)
    t.status='pending' if t.status=='completed' else 'completed'; t.save()
    return redirect('my_tasks')

# Generic private sections
def make_views(model,form_class,list_template,search):
    @login_required
    def lst(request): return crud_list(request,model,list_template,search_fields=search)
    @login_required
    def create(request): return crud_form(request,model,form_class,lst.__name__+'_list')
    return lst,create

@login_required
def portfolio_manager(request):
    return render(request,'core/portfolio_manager.html',{
      'projects':own_qs(Project,request.user),'skills':own_qs(Skill,request.user),
      'experiences':own_qs(Experience,request.user),'education':own_qs(Education,request.user),
      'achievements':own_qs(Achievement,request.user),'messages':ContactMessage.objects.all()[:20]})
@login_required
def settings_view(request):
    obj=PortfolioSettings.load()
    form=PortfolioSettingsForm(request.POST or None,request.FILES or None,instance=obj)
    if request.method=='POST' and form.is_valid():
        form.save(); messages.success(request,'Portfolio content saved.'); return redirect('settings')
    return render(request,'core/form.html',{'form':form,'title':'Portfolio Settings / Content','dashboard_layout':True})

# AI
@login_required
def ai_idea(request):
    form=IdeaGeneratorForm(request.POST or None); result=None
    if request.method=='POST' and form.is_valid():
        data=ai.generate_idea(form.cleaned_data)
        if request.POST.get('action')=='save':
            idea=ProjectIdea.objects.create(owner=request.user,**data)
            messages.success(request,'Idea saved.'); return redirect('ai_idea')
        result=data; request.session['last_idea']=data
    return render(request,'core/ai_idea.html',{'form':form,'result':result,'ideas':own_qs(ProjectIdea,request.user)})
@require_POST
@login_required
def idea_save(request):
    data=request.session.get('last_idea')
    if data: ProjectIdea.objects.create(owner=request.user,**data); messages.success(request,'Idea saved.')
    return redirect('ai_idea')
@login_required
def idea_edit(request,pk): return crud_form(request,ProjectIdea,IdeaForm,'ai_idea',pk)
@require_POST
@login_required
def idea_convert(request,pk):
    idea=get_object_or_404(own_qs(ProjectIdea,request.user),pk=pk)
    Project.objects.create(owner=request.user,name=idea.title[:200],description=idea.description,
        problem=idea.problem,features=idea.features,technologies=idea.technology_stack[:300],
        status='planned',visibility='private',is_published=False)
    messages.success(request,'Converted to a private planned project.'); return redirect('my_projects')
@login_required
def ai_assistant(request):
    form=AssistantForm(request.user,request.POST or None)
    if request.method=='POST' and form.is_valid():
        content=ai.assistant_draft(form.cleaned_data['kind'],form.cleaned_data['info'],form.cleaned_data['project'])
        AIContentDraft.objects.create(owner=request.user,project=form.cleaned_data['project'],
            kind=form.cleaned_data['kind'],prompt_info=form.cleaned_data['info'],content=content)
        messages.success(request,'Draft created. Approve it before using/publishing.'); return redirect('ai_assistant')
    return render(request,'core/ai_assistant.html',{'form':form,'drafts':own_qs(AIContentDraft,request.user)})
@require_POST
@login_required
def draft_decide(request,pk,decision):
    d=get_object_or_404(own_qs(AIContentDraft,request.user),pk=pk)
    d.status='approved' if decision=='approve' else 'rejected'; d.save()
    if decision=='approve' and d.project and d.kind=='description':
        d.project.description=d.content; d.project.save()
    messages.success(request,f'Draft {d.status}.'); return redirect('ai_assistant')
@login_required
def ai_insights_page(request):
    return render(request,'core/ai_insights.html',{'insights':ai.insights(request.user)})
