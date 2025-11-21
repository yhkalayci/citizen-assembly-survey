from django.contrib import admin
from .models import (
    Surveyer,
    Topic,
    Attributes,
    DemographicInfo,
    PairwiseComparison,
    CandidateRating,
    CandidateRanking,
    AttributeSelections,
    Questions
)

# Register your models here.

@admin.register(Surveyer)
class SurveyerAdmin(admin.ModelAdmin):
    list_display = ('browser_id', 'created_at', 'started_at', 'completed_at')
    search_fields = ('browser_id',)
    list_filter = ('created_at', 'started_at', 'completed_at')

@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('short_name', 'description')
    search_fields = ('short_name',)

@admin.register(Attributes)
class AttributesAdmin(admin.ModelAdmin):
    list_display = ('name', 'question')
    search_fields = ('name', 'question')

@admin.register(DemographicInfo)
class DemographicInfoAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'created_at')
    list_filter = ('created_at',)

@admin.register(PairwiseComparison)
class PairwiseComparisonAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'created_at', 'chosen_candidate_id')
    list_filter = ('topic', 'created_at')
    search_fields = ('surveyer__browser_id',)

@admin.register(CandidateRating)
class CandidateRatingAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'rating', 'created_at')
    list_filter = ('topic', 'created_at', 'rating')
    search_fields = ('surveyer__browser_id',)

@admin.register(CandidateRanking)
class CandidateRankingAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'created_at')
    list_filter = ('topic', 'created_at')
    search_fields = ('surveyer__browser_id',)

@admin.register(AttributeSelections)
class AttributeSelectionsAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'created_at')
    list_filter = ('topic', 'created_at')
    search_fields = ('surveyer__browser_id',)

@admin.register(Questions)
class QuestionsAdmin(admin.ModelAdmin):
    list_display = ('text', 'type', 'topic')
    list_filter = ('type', 'topic')
    search_fields = ('text',)
