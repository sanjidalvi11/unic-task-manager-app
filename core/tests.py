from datetime import timedelta
from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from .models import *
from . import ai
User=get_user_model()

@override_settings(OWNER_EMAIL='owner@example.com',EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class UnicTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_user(username='sanjid',email='owner@example.com',is_staff=True)
        cat=ProjectCategory.objects.create(name='Django')
        self.pub=Project.objects.create(owner=self.owner,category=cat,name='Public Proj',description='shown',status='completed',visibility='public',is_published=True)
        self.priv=Project.objects.create(owner=self.owner,category=cat,name='Secret Proj',description='hidden',status='in_progress',visibility='private',is_published=False)
        Skill.objects.create(owner=self.owner,name='Power BI',category='BI',proficiency=70)
        Task.objects.create(owner=self.owner,title='Private Task XYZ',status='pending')
        JobApplication.objects.create(owner=self.owner,company='SecretCorp',position='Analyst',status='applied')
        client=FreelanceClient.objects.create(owner=self.owner,name='Secret Client')
        fp=FreelanceProject.objects.create(owner=self.owner,client=client,project_name='Secret Gig',budget=100)
        Payment.objects.create(owner=self.owner,freelance_project=fp,amount=50)
    def login(self):
        self.client.force_login(self.owner)
        if not self.client.session.session_key: self.client.session.create()
        ActiveSession.objects.update_or_create(user=self.owner,defaults={'session_key':self.client.session.session_key,'last_seen':timezone.now()})
    # public
    def test_public_pages(self):
        for name in ['home','portfolio','portfolio_featured','portfolio_case','experience','skills','journey','journey_completed','journey_in_progress','journey_upcoming','public_analytics','contact','login','resume']:
            self.assertEqual(self.client.get(reverse(name)).status_code,200,name)
    def test_private_project_not_public(self):
        r=self.client.get(reverse('portfolio')); self.assertContains(r,'Public Proj'); self.assertNotContains(r,'Secret Proj')
        self.assertEqual(self.client.get(reverse('project_detail',kwargs={'slug':self.priv.slug})).status_code,404)
        self.assertEqual(self.client.get(reverse('project_detail',kwargs={'slug':self.pub.slug})).status_code,200)
    def test_public_analytics_no_private_leak(self):
        r=self.client.get(reverse('public_analytics'))
        for secret in ['Secret Proj','Private Task XYZ','SecretCorp','Secret Client','Secret Gig']:
            self.assertNotContains(r,secret)
        r=self.client.get(reverse('home'))
        for secret in ['Secret Proj','Private Task XYZ','SecretCorp']:
            self.assertNotContains(r,secret)
    def test_contact_saves(self):
        self.client.post(reverse('contact'),{'name':'A','email':'a@example.com','subject':'Hi','message':'Hello'})
        self.assertTrue(ContactMessage.objects.filter(name='A').exists())
    def test_private_redirect(self):
        for name in ['dashboard','my_tasks','my_projects','jobs','clients','analytics','reports','settings','ai_idea','ai_assistant']:
            self.assertEqual(self.client.get(reverse(name)).status_code,302,name)
    # OTP
    def test_otp_approved_only(self):
        self.client.post(reverse('login'),{'email':'stranger@example.com'})
        self.assertEqual(len(mail.outbox),0)
        self.assertFalse(OTPCode.objects.filter(email='stranger@example.com').exists())
        self.client.post(reverse('login'),{'email':'owner@example.com'})
        self.assertEqual(len(mail.outbox),1)
        self.assertTrue(OTPCode.objects.filter(email='owner@example.com').exists())
    def test_otp_wrong_expired_reused(self):
        OTPCode.objects.create(email='owner@example.com',code_hash=make_password('123456'),expires_at=timezone.now()+timedelta(minutes=10))
        s=self.client.session; s['otp_email']='owner@example.com'; s.save()
        self.client.post(reverse('otp_verify'),{'code':'000000'})
        self.assertNotIn('_auth_user_id',self.client.session)
        r=self.client.post(reverse('otp_verify'),{'code':'123456'})
        self.assertIn('_auth_user_id',self.client.session)
        # reused: logout then try same code again
        self.client.post(reverse('logout'))
        s=self.client.session; s['otp_email']='owner@example.com'; s.save()
        self.client.post(reverse('otp_verify'),{'code':'123456'})
        self.assertNotIn('_auth_user_id',self.client.session)
        # expired
        OTPCode.objects.create(email='owner@example.com',code_hash=make_password('654321'),expires_at=timezone.now()-timedelta(minutes=1))
        self.client.post(reverse('otp_verify'),{'code':'654321'})
        self.assertNotIn('_auth_user_id',self.client.session)
    def test_otp_rate_limit(self):
        for _ in range(3):
            OTPCode.objects.create(email='owner@example.com',code_hash=make_password('111111'),expires_at=timezone.now()+timedelta(minutes=10))
        self.client.post(reverse('login'),{'email':'owner@example.com'})
        self.assertEqual(len(mail.outbox),0)
    def test_single_session_block(self):
        c1=Client(); c1.force_login(self.owner)
        if not c1.session.session_key: c1.session.create()
        ActiveSession.objects.create(user=self.owner,session_key=c1.session.session_key,last_seen=timezone.now())
        OTPCode.objects.create(email='owner@example.com',code_hash=make_password('123456'),expires_at=timezone.now()+timedelta(minutes=10))
        c2=Client(); s=c2.session; s['otp_email']='owner@example.com'; s.save()
        c2.post(reverse('otp_verify'),{'code':'123456'})
        self.assertNotIn('_auth_user_id',c2.session)
        # after lock expires, login works
        ActiveSession.objects.update(last_seen=timezone.now()-timedelta(hours=3))
        OTPCode.objects.create(email='owner@example.com',code_hash=make_password('222222'),expires_at=timezone.now()+timedelta(minutes=10))
        s=c2.session; s['otp_email']='owner@example.com'; s.save()
        c2.post(reverse('otp_verify'),{'code':'222222'})
        self.assertIn('_auth_user_id',c2.session)
    # CRUD
    def test_task_project_job_client_crud(self):
        self.login()
        self.client.post(reverse('task_add'),{'title':'New Task','priority':'high','status':'pending','category':'Work'})
        t=Task.objects.get(title='New Task'); self.assertEqual(t.owner,self.owner)
        self.client.post(reverse('task_complete',args=[t.pk])); t.refresh_from_db(); self.assertEqual(t.status,'completed')
        self.client.post(reverse('project_add'),{'name':'New Proj','status':'planned','visibility':'private','progress':10})
        p=Project.objects.get(name='New Proj'); self.assertFalse(p.is_public)
        self.client.post(reverse('project_publish',args=[p.pk])); p.refresh_from_db()
        self.assertTrue(p.is_public)
        self.client.post(reverse('jobs_add'),{'company':'Acme','position':'Analyst','status':'applied'})
        self.assertTrue(JobApplication.objects.filter(company='Acme').exists())
        self.client.post(reverse('clients_add'),{'name':'Client B'})
        self.assertTrue(FreelanceClient.objects.filter(name='Client B').exists())
    def test_owner_scope(self):
        other=User.objects.create_user(username='other',email='o@example.com')
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse('task_edit',args=[Task.objects.first().pk])).status_code,404)
    def test_ai_idea_and_assistant(self):
        self.login()
        r=self.client.post(reverse('ai_idea'),{'skill_level':'beginner','technology':'Django','category':'Web Development','difficulty':'easy','available_time':'1 week','career_goal':'Data Analyst','interest':'sales'})
        self.assertContains(r,'Sales')
        self.client.post(reverse('idea_save'))
        idea=ProjectIdea.objects.first(); self.assertIsNotNone(idea)
        self.client.post(reverse('idea_convert',args=[idea.pk]))
        self.assertTrue(Project.objects.filter(name__icontains='Sales',visibility='private',is_published=False).exists())
        self.client.post(reverse('ai_assistant'),{'kind':'description','info':'Built a sales dashboard in Power BI.'})
        d=AIContentDraft.objects.first(); self.assertEqual(d.status,'draft')
        self.client.post(reverse('draft_decide',args=[d.pk,'approve'])); d.refresh_from_db(); self.assertEqual(d.status,'approved')
    def test_ai_insights_and_seed(self):
        self.assertTrue(ai.insights(self.owner))
        from django.core.management import call_command
        call_command('seed_portfolio'); call_command('seed_portfolio')
        self.assertTrue(Project.objects.filter(name='Unic Task Manager').exists())
        self.assertEqual(Project.objects.filter(name='Unic Task Manager').count(),1)

import json as _json
from io import BytesIO as _BytesIO
from django.core.files.uploadedfile import SimpleUploadedFile as _Upload
from django.db import connection as _conn
from . import backup as _backup
from .analytics_engine import parse_filters as _pf, kpis as _kpis, chart_data as _chart

@override_settings(OWNER_EMAIL='owner@example.com',EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class BackupAndNextPhaseTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_user(username='sanjid',email='owner@example.com',is_staff=True)
        self.owner.set_password('secret-pass-123'); self.owner.save()
        cat=ProjectCategory.objects.create(name='Django')
        self.cat2=ProjectCategory.objects.create(name='Power BI')
        self.proj=Project.objects.create(owner=self.owner,category=cat,name='Backup Proj',slug='backup-proj',
            description='d',status='in_progress',visibility='public',is_published=True,progress=40,
            image='projects/backup-proj.png')
        ProjectMilestone.objects.create(project=self.proj,title='M1',is_done=True)
        ProjectImage.objects.create(project=self.proj,image='projects/screenshots/s1.png',caption='shot')
        Task.objects.create(owner=self.owner,project=self.proj,title='Backup Task',status='pending',
            deadline=timezone.localdate()+timedelta(days=3))
        Skill.objects.create(owner=self.owner,name='Django',category='Web',proficiency=60)
        Experience.objects.create(owner=self.owner,company='Acme',position='Analyst',is_published=True)
        Education.objects.create(owner=self.owner,institution='National University',degree='BBA')
        JobApplication.objects.create(owner=self.owner,company='Beta',position='Data Analyst',status='applied',
            application_date=timezone.localdate())
        client=FreelanceClient.objects.create(owner=self.owner,name='Client A')
        fp=FreelanceProject.objects.create(owner=self.owner,client=client,project_name='Gig A',budget=200)
        Payment.objects.create(owner=self.owner,freelance_project=fp,amount=80)
        ProjectIdea.objects.create(owner=self.owner,title='Idea A',description='idea')
        PortfolioSettings.load()
        OTPCode.objects.create(email='owner@example.com',code_hash=make_password('123456'),
            expires_at=timezone.now()+timedelta(minutes=10))
    def login(self):
        self.client.force_login(self.owner)
        if not self.client.session.session_key: self.client.session.create()
        ActiveSession.objects.update_or_create(user=self.owner,
            defaults={'session_key':self.client.session.session_key,'last_seen':timezone.now()})
    def upload(self,payload,mode='skip'):
        raw=payload if isinstance(payload,bytes) else _json.dumps(payload).encode()
        return self.client.post(reverse('backup_import'),
            {'file':_Upload('backup.json',raw,content_type='application/json'),'mode':mode})
    # ---- export ----
    def test_export_requires_login_and_has_all_sections_no_secrets(self):
        self.assertEqual(self.client.get(reverse('backup_export')).status_code,302)
        self.login()
        r=self.client.get(reverse('backup_export')); self.assertEqual(r.status_code,200)
        payload=_json.loads(r.content)
        self.assertEqual(payload['app'],'Unic Task Manager'); self.assertEqual(payload['schema_version'],1)
        self.assertTrue(payload['exported_at'])
        for section in _backup.SECTIONS:
            self.assertIn(section,payload['data'],section)
        self.assertEqual(payload['counts']['projects'],1)
        proj=payload['data']['projects'][0]
        self.assertEqual(proj['image'],'projects/backup-proj.png')  # path only, no binary
        self.assertEqual(proj['milestones'][0]['title'],'M1')
        self.assertEqual(proj['screenshots'][0]['image'],'projects/screenshots/s1.png')
        self.assertEqual(payload['data']['freelance_clients'][0]['projects'][0]['payments'][0]['amount'],'80.00')
        text=r.content.decode().lower()
        for secret in ['password','otp','code_hash','api_key','session_key','secret-pass-123',
                       self.owner.password.lower()]:
            self.assertNotIn(secret,text)
    def test_export_single_section(self):
        self.login()
        payload=_json.loads(self.client.get(reverse('backup_export')+'?section=tasks').content)
        self.assertEqual(list(payload['data'].keys()),['tasks'])
        self.assertEqual(self.client.get(reverse('backup_export')+'?section=users').status_code,404)
    # ---- import ----
    def test_import_round_trip_and_duplicate_skip(self):
        self.login()
        payload=_json.loads(self.client.get(reverse('backup_export')).content)
        # wipe owner data, restore from backup
        Project.objects.filter(owner=self.owner).delete()
        Task.objects.filter(owner=self.owner).delete()
        Skill.objects.filter(owner=self.owner).delete()
        r=self.upload(payload); self.assertEqual(r.status_code,302)
        self.assertTrue(Project.objects.filter(owner=self.owner,name='Backup Proj').exists())
        self.assertTrue(Task.objects.filter(owner=self.owner,title='Backup Task').exists())
        self.assertTrue(Skill.objects.filter(owner=self.owner,name='Django').exists())
        p=Project.objects.get(owner=self.owner,name='Backup Proj')
        self.assertEqual(p.image.name,'projects/backup-proj.png')
        self.assertTrue(p.milestones.filter(title='M1').exists())
        counts=(Project.objects.filter(owner=self.owner).count(),Task.objects.filter(owner=self.owner).count())
        self.upload(payload)  # duplicate import, skip mode
        self.assertEqual(counts,(Project.objects.filter(owner=self.owner).count(),
                                 Task.objects.filter(owner=self.owner).count()))
    def test_import_update_mode(self):
        self.login()
        payload={'app':'Unic Task Manager','schema_version':1,'data':{'skills':[
            {'name':'Django','category':'Web Development','proficiency':90,'description':'updated'}]}}
        self.upload(payload,mode='update')
        s=Skill.objects.get(owner=self.owner,name='Django')
        self.assertEqual(s.proficiency,90); self.assertEqual(Skill.objects.filter(owner=self.owner,name='Django').count(),1)
    def test_import_invalid_imports_nothing(self):
        self.login(); before=Skill.objects.count()
        self.upload(b'{not json')
        self.upload({'app':'Unic Task Manager','data':{'skills':[{'category':'x'}]}})  # missing name
        self.upload({'app':'Unic Task Manager','data':{'tasks':[{'title':'T','status':'bogus'}]}})
        self.upload({'app':'Other App','data':{'skills':[{'name':'Hacked'}]}})
        self.assertEqual(Skill.objects.count(),before)
        self.assertFalse(Task.objects.filter(title='T').exists())
    def test_import_sensitive_keys_ignored(self):
        self.login()
        payload={'app':'Unic Task Manager','schema_version':1,
                 'password':'x','api_key':'y','session_key':'z',
                 'data':{'skills':[{'name':'Safe Skill','password':'p','otp_code':'123456',
                                     'api_key':'k','session_token':'t'}],
                         'portfolio_settings':{'name':'Sanjid Alvi','secret_key':'nope'}}}
        self.upload(payload)
        self.assertTrue(Skill.objects.filter(owner=self.owner,name='Safe Skill').exists())
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password('secret-pass-123'))  # unchanged
    def test_import_requires_login(self):
        r=self.upload({'data':{'skills':[{'name':'Nope'}]}})
        self.assertEqual(r.status_code,302)
        self.assertFalse(Skill.objects.filter(name='Nope').exists())
    # ---- persistence ----
    def test_data_persists_across_logout_and_reconnect(self):
        self.login()
        self.client.post(reverse('task_add'),{'title':'Persist Task','priority':'high','status':'pending'})
        self.client.post(reverse('logout'))
        _conn.close()  # simulate server restart: fresh DB connection
        self.assertTrue(Task.objects.filter(owner=self.owner,title='Persist Task').exists())
        self.login()
        r=self.client.get(reverse('my_tasks')); self.assertContains(r,'Persist Task')
        r=self.client.get(reverse('analytics')); self.assertContains(r,'Business Intelligence')
    def test_media_reference_saved(self):
        from PIL import Image
        buf=_BytesIO(); Image.new('RGB',(10,10),'purple').save(buf,format='PNG')
        self.login()
        with override_settings(MEDIA_ROOT='/tmp/unic-test-media'):
            r=self.client.post(reverse('screenshot_add',args=[self.proj.pk]),
                {'image':_Upload('shot.png',buf.getvalue(),content_type='image/png'),'caption':'new'})
        self.assertEqual(r.status_code,302)
        img=ProjectImage.objects.filter(project=self.proj,caption='new').first()
        self.assertIsNotNone(img); self.assertTrue(img.image.name.startswith('projects/screenshots/'))
    # ---- analytics filters / pandas fallback ----
    def test_analytics_filters_server_side(self):
        Project.objects.create(owner=self.owner,category=self.cat2,name='BI Proj',status='completed',
            visibility='public',is_published=True,progress=100)
        all_k=_kpis(self.owner); self.assertEqual(all_k['total_projects'],2)
        f=_pf({'category':'django'})
        self.assertEqual(_kpis(self.owner,f)['total_projects'],1)
        f=_pf({'status':'completed'})
        k=_kpis(self.owner,f); self.assertEqual(k['total_projects'],1); self.assertEqual(k['completed_projects'],1)
        future=(timezone.localdate()+timedelta(days=30)).isoformat()
        f=_pf({'date_from':future}); self.assertEqual(_kpis(self.owner,f)['total_projects'],0)
        chart=_chart(self.owner,_pf({'category':'power-bi'}))
        self.assertEqual(chart['category_pie']['labels'],['Power BI'])
        self.login()
        r=self.client.get(reverse('analytics')+'?category=django')
        self.assertContains(r,'Business Intelligence'); self.assertContains(r,'name="date_from"')
        r=self.client.get(reverse('dashboard')+'?status=completed')
        self.assertEqual(r.status_code,200)
    # ---- resume PDF ----
    def test_resume_pdf_and_txt(self):
        r=self.client.get(reverse('resume'))
        self.assertEqual(r.status_code,200); self.assertEqual(r['Content-Type'],'application/pdf')
        self.assertTrue(r.content.startswith(b'%PDF')); self.assertIn(b'%%EOF',r.content)
        self.assertIn(b'Sanjid Alvi',r.content)
        r=self.client.get(reverse('resume')+'?format=txt')
        self.assertIn(b'Sanjid Alvi',r.content)
