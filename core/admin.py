from django.contrib import admin
from . import models
for m in [models.UserProfile,models.PortfolioSettings,models.ProjectCategory,models.Project,models.ProjectImage,models.ProjectMilestone,models.Task,models.Skill,models.Experience,models.Education,models.Achievement,models.JobApplication,models.FreelanceClient,models.FreelanceProject,models.Payment,models.ProjectIdea,models.AIContentDraft,models.ContactMessage,models.ActivityLog]:
    admin.site.register(m)
