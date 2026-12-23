from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

class TimeStamped(models.Model):
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta: abstract=True

class UserProfile(TimeStamped):
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='profile')
    display_name=models.CharField(max_length=120,default='Sanjid Alvi')
    title=models.CharField(max_length=200,default='Data Analyst & Django Developer')
    bio=models.TextField(blank=True)
    location=models.CharField(max_length=120,blank=True,default='Bangladesh')
    photo=models.ImageField(upload_to='profile/',blank=True,null=True)
    def __str__(self): return self.display_name

class PortfolioSettings(TimeStamped):
    """Singleton editable public content."""
    name=models.CharField(max_length=120,default='Sanjid Alvi')
    title=models.CharField(max_length=200,default='Data Analyst & Django Developer')
    tagline=models.CharField(max_length=300,default='Turning Data into Insights and Ideas into Real Projects.')
    intro=models.TextField(default='I build Power BI and Excel dashboards, SQL analysis, and Django web applications.')
    about=models.TextField(blank=True)
    email_public=models.EmailField(blank=True,help_text='Only fill if you want it shown publicly.')
    github_url=models.URLField(default='https://github.com/sanjidalvi11')
    linkedin_url=models.URLField(default='https://www.linkedin.com/in/sanjid-alvi/')
    fiverr_url=models.URLField(default='https://www.fiverr.com/sanjidalvi')
    profile_image=models.ImageField(upload_to='profile/',blank=True,null=True)
    resume_text=models.TextField(blank=True)
    def __str__(self): return self.name
    @classmethod
    def load(cls):
        obj,_=cls.objects.get_or_create(pk=1); return obj

class ProjectCategory(TimeStamped):
    name=models.CharField(max_length=100,unique=True)
    slug=models.SlugField(unique=True,blank=True)
    def save(self,*a,**k):
        self.slug=self.slug or slugify(self.name); super().save(*a,**k)
    def __str__(self): return self.name

class Project(TimeStamped):
    STATUS=[('completed','Completed'),('in_progress','In Progress'),('planned','Planned')]
    VIS=[('private','Private'),('public','Public'),('featured','Featured')]
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='projects',null=True,blank=True)
    category=models.ForeignKey(ProjectCategory,on_delete=models.SET_NULL,null=True,blank=True,related_name='projects')
    name=models.CharField(max_length=200)
    slug=models.SlugField(unique=True,blank=True)
    description=models.TextField(blank=True)
    overview=models.TextField(blank=True); problem=models.TextField(blank=True); objectives=models.TextField(blank=True)
    solution=models.TextField(blank=True); features=models.TextField(blank=True); process=models.TextField(blank=True)
    challenges=models.TextField(blank=True); results=models.TextField(blank=True); lessons=models.TextField(blank=True)
    technologies=models.CharField(max_length=300,blank=True,help_text='Comma separated')
    status=models.CharField(max_length=20,choices=STATUS,default='planned')
    visibility=models.CharField(max_length=20,choices=VIS,default='private')
    is_published=models.BooleanField(default=False)
    is_case_study=models.BooleanField(default=False)
    progress=models.PositiveSmallIntegerField(default=0,blank=True)
    deadline=models.DateField(null=True,blank=True)
    github_url=models.URLField(blank=True); live_url=models.URLField(blank=True)
    image=models.ImageField(upload_to='projects/',blank=True,null=True)
    sort_order=models.IntegerField(default=0,blank=True)
    class Meta: ordering=['sort_order','-created_at']
    def save(self,*a,**k):
        if not self.slug:
            base=slugify(self.name) or 'project'; slug=base; i=2
            while Project.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug=f'{base}-{i}'; i+=1
            self.slug=slug
        self.progress=max(0,min(100,self.progress))
        if self.status=='completed': self.progress=100
        super().save(*a,**k)
    @property
    def is_public(self): return self.is_published and self.visibility in ('public','featured')
    @property
    def tech_list(self): return [t.strip() for t in self.technologies.split(',') if t.strip()]
    def get_absolute_url(self): return reverse('project_detail',kwargs={'slug':self.slug})
    def __str__(self): return self.name

class ProjectImage(TimeStamped):
    project=models.ForeignKey(Project,on_delete=models.CASCADE,related_name='images')
    image=models.ImageField(upload_to='projects/screenshots/')
    caption=models.CharField(max_length=200,blank=True)
    def __str__(self): return self.caption or f'Image for {self.project}'

class ProjectMilestone(TimeStamped):
    project=models.ForeignKey(Project,on_delete=models.CASCADE,related_name='milestones')
    title=models.CharField(max_length=200); description=models.TextField(blank=True)
    due_date=models.DateField(null=True,blank=True); is_done=models.BooleanField(default=False)
    def __str__(self): return self.title

class Task(TimeStamped):
    PRIORITY=[('low','Low'),('medium','Medium'),('high','High'),('urgent','Urgent')]
    STATUS=[('pending','Pending'),('in_progress','In Progress'),('completed','Completed'),('cancelled','Cancelled')]
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='tasks')
    project=models.ForeignKey(Project,on_delete=models.SET_NULL,null=True,blank=True,related_name='tasks')
    title=models.CharField(max_length=200); description=models.TextField(blank=True)
    category=models.CharField(max_length=100,blank=True)
    priority=models.CharField(max_length=10,choices=PRIORITY,default='medium')
    status=models.CharField(max_length=20,choices=STATUS,default='pending')
    start_date=models.DateField(null=True,blank=True); deadline=models.DateField(null=True,blank=True)
    completed_at=models.DateTimeField(null=True,blank=True); notes=models.TextField(blank=True)
    class Meta: ordering=['deadline','-created_at']
    @property
    def is_overdue(self):
        return bool(self.deadline and self.deadline<timezone.localdate() and self.status not in ('completed','cancelled'))
    def save(self,*a,**k):
        if self.status=='completed' and not self.completed_at: self.completed_at=timezone.now()
        if self.status!='completed': self.completed_at=None
        super().save(*a,**k)
    def __str__(self): return self.title

class Skill(TimeStamped):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='skills',null=True,blank=True)
    name=models.CharField(max_length=100); category=models.CharField(max_length=100,blank=True)
    proficiency=models.PositiveSmallIntegerField(default=50,blank=True)
    description=models.TextField(blank=True)
    related_projects=models.ManyToManyField(Project,blank=True,related_name='skills')
    is_published=models.BooleanField(default=True)
    class Meta: ordering=['category','name']
    def save(self,*a,**k):
        self.proficiency=max(0,min(100,self.proficiency)); super().save(*a,**k)
    def __str__(self): return self.name

class Experience(TimeStamped):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='experiences',null=True,blank=True)
    company=models.CharField(max_length=200); position=models.CharField(max_length=200)
    start_date=models.DateField(null=True,blank=True); end_date=models.DateField(null=True,blank=True)
    is_current=models.BooleanField(default=False)
    responsibilities=models.TextField(blank=True); technologies=models.CharField(max_length=300,blank=True)
    achievements=models.TextField(blank=True); is_published=models.BooleanField(default=False)
    class Meta: ordering=['-start_date']
    def __str__(self): return f'{self.position} at {self.company}'

class Education(TimeStamped):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='education',null=True,blank=True)
    institution=models.CharField(max_length=200); degree=models.CharField(max_length=200)
    field=models.CharField(max_length=200,blank=True)
    start_date=models.DateField(null=True,blank=True); end_date=models.DateField(null=True,blank=True)
    description=models.TextField(blank=True); is_published=models.BooleanField(default=True)
    def __str__(self): return f'{self.degree} - {self.institution}'

class Achievement(TimeStamped):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='achievements',null=True,blank=True)
    title=models.CharField(max_length=200); description=models.TextField(blank=True)
    date=models.DateField(null=True,blank=True); is_published=models.BooleanField(default=False)
    def __str__(self): return self.title

class JobApplication(TimeStamped):
    STATUS=[('planned','Planned'),('applied','Applied'),('under_review','Under Review'),('interview','Interview'),('offer','Offer'),('rejected','Rejected'),('withdrawn','Withdrawn')]
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='job_applications')
    company=models.CharField(max_length=200); position=models.CharField(max_length=200)
    application_date=models.DateField(null=True,blank=True); job_url=models.URLField(blank=True)
    location=models.CharField(max_length=200,blank=True); salary=models.CharField(max_length=100,blank=True)
    status=models.CharField(max_length=20,choices=STATUS,default='planned')
    interview_date=models.DateField(null=True,blank=True); follow_up_date=models.DateField(null=True,blank=True)
    notes=models.TextField(blank=True)
    class Meta: ordering=['-created_at']
    def __str__(self): return f'{self.position} at {self.company}'

class FreelanceClient(TimeStamped):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='clients')
    name=models.CharField(max_length=200); email=models.EmailField(blank=True)
    company=models.CharField(max_length=200,blank=True); notes=models.TextField(blank=True)
    def __str__(self): return self.name

class FreelanceProject(TimeStamped):
    STATUS=[('pending','Pending'),('in_progress','In Progress'),('completed','Completed'),('cancelled','Cancelled')]
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='freelance_projects')
    client=models.ForeignKey(FreelanceClient,on_delete=models.CASCADE,related_name='projects')
    project_name=models.CharField(max_length=200); service_type=models.CharField(max_length=200,blank=True)
    budget=models.DecimalField(max_digits=12,decimal_places=2,default=0,blank=True)
    deadline=models.DateField(null=True,blank=True)
    status=models.CharField(max_length=20,choices=STATUS,default='pending'); notes=models.TextField(blank=True)
    @property
    def paid(self): return self.payments.aggregate(s=models.Sum('amount'))['s'] or 0
    def __str__(self): return self.project_name

class Payment(TimeStamped):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='payments')
    freelance_project=models.ForeignKey(FreelanceProject,on_delete=models.CASCADE,related_name='payments')
    amount=models.DecimalField(max_digits=12,decimal_places=2)
    date=models.DateField(default=timezone.localdate); method=models.CharField(max_length=100,blank=True)
    notes=models.TextField(blank=True)
    def __str__(self): return f'{self.amount} for {self.freelance_project}'

class ProjectIdea(TimeStamped):
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='ideas')
    title=models.CharField(max_length=300); description=models.TextField(blank=True)
    problem=models.TextField(blank=True); features=models.TextField(blank=True)
    technology_stack=models.TextField(blank=True); database_design=models.TextField(blank=True)
    roadmap=models.TextField(blank=True); learning_outcomes=models.TextField(blank=True)
    portfolio_value=models.TextField(blank=True)
    inputs=models.JSONField(default=dict,blank=True)
    is_saved=models.BooleanField(default=True)
    def __str__(self): return self.title

class AIContentDraft(TimeStamped):
    KIND=[('description','Project Description'),('case_study','Case Study'),('improve','Improve Content'),('features','Suggest Features'),('roadmap','Roadmap'),('skills','Recommend Skills'),('improvements','Improvements')]
    STATUS=[('draft','Draft - needs approval'),('approved','Approved'),('rejected','Rejected')]
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='ai_drafts')
    project=models.ForeignKey(Project,on_delete=models.SET_NULL,null=True,blank=True,related_name='ai_drafts')
    kind=models.CharField(max_length=30,choices=KIND); prompt_info=models.TextField(blank=True)
    content=models.TextField(); status=models.CharField(max_length=20,choices=STATUS,default='draft')
    def __str__(self): return f'{self.get_kind_display()} draft'

class ContactMessage(TimeStamped):
    name=models.CharField(max_length=120); email=models.EmailField()
    subject=models.CharField(max_length=200,blank=True); message=models.TextField()
    is_read=models.BooleanField(default=False)
    class Meta: ordering=['-created_at']
    def __str__(self): return f'{self.name}: {self.subject}'

class ActivityLog(TimeStamped):
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True)
    action=models.CharField(max_length=200); details=models.TextField(blank=True)
    class Meta: ordering=['-created_at']
    def __str__(self): return self.action

class OTPCode(TimeStamped):
    email=models.EmailField(db_index=True); code_hash=models.CharField(max_length=128)
    expires_at=models.DateTimeField(); attempts=models.PositiveSmallIntegerField(default=0)
    is_used=models.BooleanField(default=False)
    class Meta: ordering=['-created_at']

class ActiveSession(TimeStamped):
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='active_session')
    session_key=models.CharField(max_length=100)
    last_seen=models.DateTimeField(default=timezone.now)
    def is_expired(self):
        return timezone.now()-self.last_seen>timezone.timedelta(hours=2)
