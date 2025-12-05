from django.contrib import admin
from .models import Statistics
from .tasks import compute_statistics

@admin.action(description='Compute Statistics')
def run_compute_statistics(modeladmin, request, queryset):
    compute_statistics()
    modeladmin.message_user(request, "Statistics computation started in the background.")

@admin.register(Statistics)
class StatisticsAdmin(admin.ModelAdmin):
    list_display = ('id', 'date')
    actions = [run_compute_statistics]
