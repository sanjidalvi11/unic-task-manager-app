from django import forms
from django.core.exceptions import ValidationError
from .models import *
DATE=forms.DateInput(attrs={'type':'date','class':'form-control'})
class Styled(forms.ModelForm):
    def __init__(self,*a,**k):
        super().__init__(*a,**k)
        for f in self.fields.values():
            cls='form-select' if isinstance(f.widget,forms.Select) else 'form-check-input' if isinstance(f.widget,forms.CheckboxInput) else 'form-control'
            f.widget.attrs.setdefault('class',cls)

MAX_IMAGE_BYTES=5*1024*1024
ALLOWED_IMAGE_TYPES={'image/png','image/jpeg','image/gif','image/webp'}
def validate_image_upload(f):
    if not f: return f
    if getattr(f,'size',0)>MAX_IMAGE_BYTES:
        raise ValidationError('Image is too large (max 5 MB).')
    ctype=getattr(f,'content_type','')
    if ctype and ctype not in ALLOWED_IMAGE_TYPES:
        raise ValidationError('Only PNG, JPG, GIF or WebP images are allowed.')
    return f
class ImageValidationMixin:
    def clean_image(self): return validate_image_upload(self.cleaned_data.get('image'))
    def clean_profile_image(self): return validate_image_upload(self.cleaned_data.get('profile_image'))
    def clean_photo(self): return validate_image_upload(self.cleaned_data.get('photo'))
class ProjectForm(ImageValidationMixin,Styled):
    class Meta:
        model=Project; exclude=['owner','slug']
        widgets={'deadline':DATE}
class MilestoneForm(Styled):
    class Meta: model=ProjectMilestone; fields=['title','description','due_date','is_done']; widgets={'due_date':DATE}
class ProjectImageForm(ImageValidationMixin,Styled):
    class Meta: model=ProjectImage; fields=['image','caption']
class TaskForm(Styled):
    class Meta: model=Task; exclude=['owner','completed_at']; widgets={'start_date':DATE,'deadline':DATE}
class SkillForm(Styled):
    class Meta: model=Skill; exclude=['owner']
class ExperienceForm(Styled):
    class Meta: model=Experience; exclude=['owner']; widgets={'start_date':DATE,'end_date':DATE}
class EducationForm(Styled):
    class Meta: model=Education; exclude=['owner']; widgets={'start_date':DATE,'end_date':DATE}
class AchievementForm(Styled):
    class Meta: model=Achievement; exclude=['owner']; widgets={'date':DATE}
class JobApplicationForm(Styled):
    class Meta: model=JobApplication; exclude=['owner']; widgets={'application_date':DATE,'interview_date':DATE,'follow_up_date':DATE}
class ClientForm(Styled):
    class Meta: model=FreelanceClient; exclude=['owner']
class FreelanceProjectForm(Styled):
    class Meta: model=FreelanceProject; exclude=['owner']; widgets={'deadline':DATE}
class PaymentForm(Styled):
    class Meta: model=Payment; exclude=['owner']; widgets={'date':DATE}
class PortfolioSettingsForm(ImageValidationMixin,Styled):
    class Meta: model=PortfolioSettings; exclude=[]
class ContactForm(Styled):
    class Meta: model=ContactMessage; fields=['name','email','subject','message']
class IdeaForm(Styled):
    class Meta: model=ProjectIdea; exclude=['owner','inputs','is_saved']
class EmailOTPForm(forms.Form):
    email=forms.EmailField(widget=forms.EmailInput(attrs={'class':'form-control','placeholder':'Approved email'}))
class OTPVerifyForm(forms.Form):
    code=forms.CharField(max_length=6,min_length=6,widget=forms.TextInput(attrs={'class':'form-control text-center fs-3','inputmode':'numeric','autocomplete':'one-time-code'}))
class IdeaGeneratorForm(forms.Form):
    skill_level=forms.ChoiceField(choices=[('beginner','Beginner'),('intermediate','Intermediate'),('advanced','Advanced')])
    technology=forms.CharField(max_length=100,initial='Django')
    category=forms.CharField(max_length=100,initial='Web Development')
    difficulty=forms.ChoiceField(choices=[('easy','Easy'),('medium','Medium'),('hard','Hard')])
    available_time=forms.CharField(max_length=100,initial='2 weeks')
    career_goal=forms.CharField(max_length=200,initial='Data Analyst')
    interest=forms.CharField(max_length=200,initial='dashboards')
    def __init__(self,*a,**k):
        super().__init__(*a,**k)
        for f in self.fields.values(): f.widget.attrs.setdefault('class','form-select' if isinstance(f.widget,forms.Select) else 'form-control')
class AssistantForm(forms.Form):
    kind=forms.ChoiceField(choices=AIContentDraft.KIND)
    project=forms.ModelChoiceField(queryset=Project.objects.none(),required=False)
    info=forms.CharField(widget=forms.Textarea(attrs={'rows':5}),help_text='Only information you provide will be used. Nothing is invented.')
    def __init__(self,user=None,*a,**k):
        super().__init__(*a,**k)
        if user: self.fields['project'].queryset=Project.objects.filter(owner=user)
        for f in self.fields.values(): f.widget.attrs.setdefault('class','form-select' if isinstance(f.widget,(forms.Select,)) else 'form-control')

class JSONImportForm(forms.Form):
    file=forms.FileField(help_text='Unic Task Manager JSON backup file (max 5 MB). Passwords, OTP codes, API keys and session data are never imported.')
    mode=forms.ChoiceField(choices=[('skip','Skip duplicates (safe default)'),('update','Update existing records')],initial='skip')
    def __init__(self,*a,**k):
        super().__init__(*a,**k)
        for f in self.fields.values(): f.widget.attrs.setdefault('class','form-select' if isinstance(f.widget,forms.Select) else 'form-control')
    def clean_file(self):
        f=self.cleaned_data['file']
        if f.size>5*1024*1024: raise ValidationError('Backup file is too large (max 5 MB).')
        if not f.name.lower().endswith('.json'): raise ValidationError('Please upload a .json backup file.')
        return f
