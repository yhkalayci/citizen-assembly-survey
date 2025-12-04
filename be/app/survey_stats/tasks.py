from celery import shared_task
from survey.models import Surveyer
from .models import Statistics

@shared_task
def compute_statistics():
    surveyer_count = Surveyer.objects.count()
    stats = Statistics.objects.create(
        data={'surveyer_count': surveyer_count}
    )
    return f"Statistics created with id {stats.id}"
