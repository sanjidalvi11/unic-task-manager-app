from django.core.management.base import BaseCommand
from core.models import ActiveSession
class Command(BaseCommand):
    help='Clear the single-session login lock (owner recovery)'
    def handle(self,*a,**k):
        n,_=ActiveSession.objects.all().delete()
        self.stdout.write(self.style.SUCCESS(f'Cleared {n} login lock(s). You can log in again.'))
