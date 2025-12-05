from django.http import JsonResponse
from .models import Statistics

def stats_view(request):
    try:
        latest_stats = Statistics.objects.latest('date')
        data = latest_stats.data
    except Statistics.DoesNotExist:
        data = {}
    
    return JsonResponse(data, safe=False)
