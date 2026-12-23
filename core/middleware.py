from django.utils import timezone
class SingleSessionMiddleware:
    """Keeps the active-session lock fresh for the logged-in owner."""
    def __init__(self,get_response): self.get_response=get_response
    def __call__(self,request):
        if request.user.is_authenticated and request.session.session_key:
            from .models import ActiveSession
            ActiveSession.objects.filter(user=request.user,session_key=request.session.session_key).update(last_seen=timezone.now())
        return self.get_response(request)
