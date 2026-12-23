from django.core.management.base import BaseCommand
from django.conf import settings
from django.contrib.auth import get_user_model
from core.models import *
class Command(BaseCommand):
    help='Seed honest portfolio data (idempotent)'
    def handle(self,*a,**k):
        User=get_user_model()
        owner,_=User.objects.get_or_create(email=settings.OWNER_EMAIL,defaults={'username':'sanjid','is_staff':True})
        PortfolioSettings.load()
        cats={}
        for n in ['Data Analysis','Business Intelligence','Web Development','Django','Python Automation','AI / Machine Learning']:
            cats[n],_=ProjectCategory.objects.get_or_create(name=n)
        skills=[('Power BI','Business Intelligence',75),('Excel','Data Analysis',80),('SQL','Data Analysis',70),
          ('DAX','Business Intelligence',65),('Power Query','Data Analysis',70),('PivotTables','Data Analysis',75),
          ('KPI Reporting','Business Intelligence',70),('Python','Programming',55),('Django','Web Development',55),
          ('HTML','Web Development',65),('CSS','Web Development',60),('JavaScript','Web Development',55),
          ('Git','Tools',60),('GitHub','Tools',65)]
        for name,cat,prof in skills:
            Skill.objects.update_or_create(owner=owner,name=name,defaults={'category':cat,'proficiency':prof,'is_published':True})
        projects=[
          ('Power BI Sales Dashboard','Business Intelligence','completed',100,'Power BI, DAX, Power Query','Sales dashboard with KPI cards and filters.','featured'),
          ('Excel Data Analysis','Data Analysis','completed',100,'Excel, PivotTables','Excel dashboards for customer, employee, revenue and car market data.','featured'),
          ('SQL Practice - Maven Movies','Data Analysis','completed',100,'SQL, MySQL','SQL analysis of the Maven Movies dataset with business questions.','public'),
          ('Excel Automation','Python Automation','in_progress',50,'Excel, Power Query','Automating Excel reports with formulas, Power Query and PivotTables.','public'),
          ('Retail Sales Dashboard','Business Intelligence','in_progress',60,'Power BI, DAX','Retail sales and inventory dashboard.','public'),
          ('Real Estate Dashboard','Business Intelligence','in_progress',60,'Power BI, Excel','Real estate dashboard for property sales and agents.','public'),
          ('Unic Task Manager','Django','in_progress',70,'Django, Python, HTML, CSS, JavaScript','Portfolio, task management and analytics platform.','featured'),
        ]
        for name,cat,status,prog,tech,desc,vis in projects:
            Project.objects.update_or_create(owner=owner,name=name,defaults={
              'category':cats[cat],'status':status,'progress':prog,'technologies':tech,'description':desc,
              'overview':desc,'visibility':vis,'is_published':True,
              'github_url':'https://github.com/sanjidalvi11'})
        Education.objects.update_or_create(owner=owner,institution='National University, Bangladesh',
          degree='BBA in Management',defaults={'is_published':True})
        Education.objects.update_or_create(owner=owner,institution='Ostad',
          degree='Data Analytics Certification',defaults={'description':'Issued January 2025.','is_published':True})
        self.stdout.write(self.style.SUCCESS(f"Seeded {Skill.objects.count()} skills, {Project.objects.count()} projects. Owner email from OWNER_EMAIL."))
