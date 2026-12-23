from django.urls import path
from django.contrib.auth.decorators import login_required
from . import views as v
from .models import *
from .forms import *

def section(prefix,model,form,template,search,name):
    lst=login_required(lambda r: v.crud_list(r,model,template,search_fields=search))
    create=login_required(lambda r: v.crud_form(r,model,form,name))
    edit=login_required(lambda r,pk: v.crud_form(r,model,form,name,pk))
    delete=login_required(lambda r,pk: v.crud_delete(r,model,name,pk))
    return [path(f'dashboard/{prefix}/',lst,name=name),
            path(f'dashboard/{prefix}/add/',create,name=name+'_add'),
            path(f'dashboard/{prefix}/<int:pk>/edit/',edit,name=name+'_edit'),
            path(f'dashboard/{prefix}/<int:pk>/delete/',delete,name=name+'_delete')]

urlpatterns=[
 path('',v.home,name='home'),
 path('portfolio/',v.portfolio,name='portfolio'),
 path('portfolio/featured/',v.portfolio,{'mode':'featured'},name='portfolio_featured'),
 path('portfolio/case-studies/',v.portfolio,{'mode':'case'},name='portfolio_case'),
 path('project/<slug:slug>/',v.project_detail,name='project_detail'),
 path('experience/',v.experience_page,name='experience'),
 path('skills/',v.skills_page,name='skills'),
 path('journey/',v.journey,name='journey'),
 path('journey/completed/',v.journey,{'mode':'completed'},name='journey_completed'),
 path('journey/in-progress/',v.journey,{'mode':'in_progress'},name='journey_in_progress'),
 path('journey/upcoming/',v.journey,{'mode':'planned'},name='journey_upcoming'),
 path('analytics/',v.public_analytics,name='public_analytics'),
 path('contact/',v.contact,name='contact'),
 path('resume/',v.resume,name='resume'),
 path('login/',v.login_view,name='login'),
 path('login/verify/',v.otp_verify,name='otp_verify'),
 path('logout/',v.logout_view,name='logout'),
 path('dashboard/',v.dashboard,name='dashboard'),
 path('dashboard/tasks/',v.my_tasks,name='my_tasks'),
 path('dashboard/tasks/add/',v.task_create,name='task_add'),
 path('dashboard/tasks/<int:pk>/edit/',v.task_edit,name='task_edit'),
 path('dashboard/tasks/<int:pk>/complete/',v.task_complete,name='task_complete'),
 path('dashboard/tasks/<int:pk>/delete/',login_required(lambda r,pk: v.crud_delete(r,Task,'my_tasks',pk)),name='task_delete'),
 path('dashboard/projects/',v.my_projects,name='my_projects'),
 path('dashboard/projects/add/',v.project_create,name='project_add'),
 path('dashboard/projects/<int:pk>/edit/',v.project_edit,name='project_edit'),
 path('dashboard/projects/<int:pk>/delete/',login_required(lambda r,pk: v.crud_delete(r,Project,'my_projects',pk)),name='project_delete'),
 path('dashboard/projects/<int:pk>/preview/',v.project_preview,name='project_preview'),
 path('dashboard/projects/<int:pk>/publish/',v.project_publish,name='project_publish'),
 path('dashboard/projects/<int:pk>/milestone/',v.milestone_add,name='milestone_add'),
 path('dashboard/projects/<int:pk>/screenshot/',v.screenshot_add,name='screenshot_add'),
 path('dashboard/portfolio-manager/',v.portfolio_manager,name='portfolio_manager'),
 path('dashboard/analytics/',v.analytics,name='analytics'),
 path('dashboard/reports/',v.reports,name='reports'),
 path('dashboard/reports/backup.json',v.backup_export,name='backup_export'),
 path('dashboard/reports/backup/import/',v.backup_import,name='backup_import'),
 path('dashboard/reports/export/<str:kind>.csv',v.export_csv,name='export_csv'),
 path('dashboard/reports/export/<str:kind>.xlsx',v.export_excel,name='export_excel'),
 path('dashboard/settings/',v.settings_view,name='settings'),
 path('dashboard/ai-idea/',v.ai_idea,name='ai_idea'),
 path('dashboard/ai-idea/save/',v.idea_save,name='idea_save'),
 path('dashboard/ai-idea/<int:pk>/edit/',v.idea_edit,name='idea_edit'),
 path('dashboard/ai-idea/<int:pk>/convert/',v.idea_convert,name='idea_convert'),
 path('dashboard/ai-idea/<int:pk>/delete/',login_required(lambda r,pk: v.crud_delete(r,ProjectIdea,'ai_idea',pk)),name='idea_delete'),
 path('dashboard/ai-assistant/',v.ai_assistant,name='ai_assistant'),
 path('dashboard/ai-assistant/<int:pk>/<str:decision>/',v.draft_decide,name='draft_decide'),
 path('dashboard/ai-insights/',v.ai_insights_page,name='ai_insights'),
]
urlpatterns+=section('experience',Experience,ExperienceForm,'core/simple_list.html',('company','position'),'dash_experience')
urlpatterns+=section('skills',Skill,SkillForm,'core/simple_list.html',('name','category'),'dash_skills')
urlpatterns+=section('education',Education,EducationForm,'core/simple_list.html',('institution','degree'),'dash_education')
urlpatterns+=section('achievements',Achievement,AchievementForm,'core/simple_list.html',('title',),'dash_achievements')
urlpatterns+=section('jobs',JobApplication,JobApplicationForm,'core/jobs.html',('company','position'),'jobs')
urlpatterns+=section('clients',FreelanceClient,ClientForm,'core/clients.html',('name','company'),'clients')
urlpatterns+=section('freelance-projects',FreelanceProject,FreelanceProjectForm,'core/simple_list.html',('project_name','service_type'),'freelance_projects')
urlpatterns+=section('payments',Payment,PaymentForm,'core/simple_list.html',('method',),'payments')
