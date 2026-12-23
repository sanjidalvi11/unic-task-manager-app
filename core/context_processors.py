from .models import PortfolioSettings
def site(request):
    try: return {'site':PortfolioSettings.load()}
    except Exception: return {'site':None}
