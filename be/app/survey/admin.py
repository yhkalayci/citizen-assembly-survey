import csv
from django.http import HttpResponse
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
    OpenEndedResponse,
    Questions
)

import csv
from django.http import HttpResponse
from django.contrib import admin
# Import all your models here
from .models import (
    Surveyer, Topic, Attributes, DemographicInfo, PairwiseComparison,
    CandidateRating, CandidateRanking, AttributeSelections, OpenEndedResponse, Questions, Message
)
from django.core.serializers.json import DjangoJSONEncoder # Useful for JSONField data

# --- HELPER FUNCTION ---
def flatten_json_data(modeladmin, obj):
    """
    Retrieves the display value for a field, handling FKs and JSONFields.
    Returns a dictionary of column_name: value for the row.
    """
    row_data = {}
    
    # 1. Handle regular fields and FKs
    for field in modeladmin.list_display:
        if field == 'action_checkbox':
            continue
            
        value = getattr(obj, field, None)

        if field == 'surveyer' and hasattr(value, 'browser_id'):
            row_data['Surveyer_ID'] = value.browser_id
        elif field == 'topic' and hasattr(value, 'short_name'):
            row_data['Topic_Name'] = value.short_name
        elif hasattr(value, 'pk'):
            row_data[field.capitalize()] = str(value) # Fallback for other FKs
        elif callable(value):
            row_data[field.capitalize()] = str(value())
        else:
            row_data[field.capitalize()] = str(value) if value is not None else ''

    # 2. Add JSONField data explicitly (This is where the detailed data comes from)
    # NOTE: You must customize this section for each model with JSON fields
    # as the keys/values need to be flattened into columns.
    
    return row_data

# --- GENERIC EXPORT ACTION ---
def export_as_csv(modeladmin, request, queryset):
    """
    Generic Admin action to export selected queryset as a CSV file.
    Note: This is best for models without complex JSON or many-to-many data.
    """
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="{}_export.csv"'.format(modeladmin.model.__name__)
    writer = csv.writer(response)

    # 1. Determine headers: Use list_display fields for simple models
    header = [
        'Surveyer_ID' if f == 'surveyer' else 
        'Topic_Name' if f == 'topic' else 
        f.capitalize() 
        for f in modeladmin.list_display if f != 'action_checkbox'
    ]
    writer.writerow(header)

    # 2. Write data rows
    for obj in queryset:
        row = []
        for field in modeladmin.list_display:
            if field == 'action_checkbox':
                continue
            
            value = getattr(obj, field, None)
            
            # Handle FKs to get meaningful data
            if field == 'surveyer' and hasattr(value, 'browser_id'):
                row.append(value.browser_id)
            elif field == 'topic' and hasattr(value, 'short_name'):
                row.append(value.short_name)
            elif hasattr(value, 'pk'):
                row.append(str(value))
            elif callable(value):
                row.append(str(value()))
            else:
                row.append(str(value) if value is not None else '')
                
        writer.writerow(row)

    return response

export_as_csv.short_description = "Export Selected as CSV"

def export_demographics(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="demographic_data.csv"'
    writer = csv.writer(response)

    # 1. Collect all unique answer keys (questions) across the queryset
    all_keys = set()
    for obj in queryset:
        if obj.answers:
            all_keys.update(obj.answers.keys())
            
    # 2. Define the header
    fixed_headers = ['Surveyer_ID', 'Created_At']
    sorted_keys = sorted(list(all_keys))
    header = fixed_headers + [f'Answer_{k}' for k in sorted_keys]
    writer.writerow(header)

    # 3. Write data rows
    for obj in queryset:
        row = [
            obj.surveyer.browser_id,
            obj.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        ]
        # Append answer values based on the sorted key order
        answers = obj.answers or {}
        for key in sorted_keys:
            row.append(answers.get(key, '')) # Empty string if question wasn't answered
        writer.writerow(row)

    export_demographics.short_description = "Export Demographic Data"
    return response

def export_pairwise_comparison(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="pairwise_comparison_data.csv"'
    writer = csv.writer(response)

    # Header includes fields from the JSONField (candidate details)
    header = [
        'Surveyer_ID', 'Topic_Name', 'Chosen_Candidate_ID', 'Created_At',
        'Candidate1_Data', 'Candidate2_Data'
    ]
    writer.writerow(header)

    for obj in queryset:
        row = [
            obj.surveyer.browser_id,
            obj.topic.short_name,
            obj.chosen_candidate_id,
            obj.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            # Dump JSON objects to strings for export
            DjangoJSONEncoder().encode(obj.candidate1) if obj.candidate1 else '',
            DjangoJSONEncoder().encode(obj.candidate2) if obj.candidate2 else '',
        ]
        writer.writerow(row)

    export_pairwise_comparison.short_description = "Export Pairwise Data"
    return response

def export_candidate_ratings(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="candidate_rating_data.csv"'
    writer = csv.writer(response)

    header = [
        'Surveyer_ID', 'Topic_Name', 'Rating_Value', 'Created_At',
        'Candidate_Data'
    ]
    writer.writerow(header)

    for obj in queryset:
        row = [
            obj.surveyer.browser_id,
            obj.topic.short_name,
            obj.rating,
            obj.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            # Dump JSON object to string
            DjangoJSONEncoder().encode(obj.candidate) if obj.candidate else '',
        ]
        writer.writerow(row)

    export_candidate_ratings.short_description = "Export Rating Data"
    return response

def export_candidate_ranking(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="candidate_ranking_data.csv"'
    writer = csv.writer(response)

    header = [
        'Surveyer_ID', 'Topic_Name', 'Created_At',
        'Candidates_JSON', 'Ranking_IDs_JSON'
    ]
    writer.writerow(header)

    for obj in queryset:
        row = [
            obj.surveyer.browser_id,
            obj.topic.short_name,
            obj.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            # Dump JSON objects to strings
            DjangoJSONEncoder().encode(obj.candidates) if obj.candidates else '',
            DjangoJSONEncoder().encode(obj.ranking) if obj.ranking else '',
        ]
        writer.writerow(row)

    export_candidate_ranking.short_description = "Export Ranking Data"
    return response

def export_attribute_selections(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="attribute_selections_data.csv"'
    writer = csv.writer(response)

    header = [
        'Surveyer_ID', 'Topic_Name', 'Created_At',
        'Selected_Attributes_JSON'
    ]
    writer.writerow(header)

    for obj in queryset:
        row = [
            obj.surveyer.browser_id,
            obj.topic.short_name,
            obj.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            # Dump JSON list of selected attributes to string
            DjangoJSONEncoder().encode(obj.selected_attributes) if obj.selected_attributes else '',
        ]
        writer.writerow(row)

    export_attribute_selections.short_description = "Export Attribute Selection Data"
    return response

def export_open_ended_responses(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="open_ended_responses.csv"'
    writer = csv.writer(response)

    writer.writerow(['Surveyer_ID', 'Question', 'Answer', 'Created_At', 'Updated_At'])

    for obj in queryset:
        writer.writerow([
            obj.surveyer.browser_id,
            obj.question,
            obj.answer,
            obj.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            obj.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
        ])

    export_open_ended_responses.short_description = "Export Open-Ended Responses"
    return response

# Register your models here.

@admin.register(Surveyer)
class SurveyerAdmin(admin.ModelAdmin):
    list_display = ('browser_id', 'created_at', 'started_at', 'completed_at')
    search_fields = ('browser_id',)
    list_filter = ('created_at', 'started_at', 'completed_at')
    actions = [export_as_csv]

@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('short_name', 'description')
    search_fields = ('short_name',)
    actions = [export_as_csv]

@admin.register(Attributes)
class AttributesAdmin(admin.ModelAdmin):
    list_display = ('name', 'question')
    search_fields = ('name', 'question')
    actions = [export_as_csv]

@admin.register(DemographicInfo)
class DemographicInfoAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'created_at')
    list_filter = ('created_at',)
    actions = [export_demographics]
@admin.register(PairwiseComparison)
class PairwiseComparisonAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'created_at', 'chosen_candidate_id')
    list_filter = ('topic', 'created_at')
    search_fields = ('surveyer__browser_id',)
    actions = [export_pairwise_comparison]

@admin.register(CandidateRating)
class CandidateRatingAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'rating', 'created_at')
    list_filter = ('topic', 'created_at', 'rating')
    search_fields = ('surveyer__browser_id',)
    actions = [export_candidate_ratings]

@admin.register(CandidateRanking)
class CandidateRankingAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'created_at')
    list_filter = ('topic', 'created_at')
    search_fields = ('surveyer__browser_id',)
    actions = [export_candidate_ranking]

@admin.register(AttributeSelections)
class AttributeSelectionsAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'topic', 'created_at')
    list_filter = ('topic', 'created_at')
    search_fields = ('surveyer__browser_id',)
    actions = [export_attribute_selections]

@admin.register(OpenEndedResponse)
class OpenEndedResponseAdmin(admin.ModelAdmin):
    list_display = ('surveyer', 'created_at', 'updated_at')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('surveyer__browser_id', 'answer')
    actions = [export_open_ended_responses]

@admin.register(Questions)
class QuestionsAdmin(admin.ModelAdmin):
    list_display = ('text', 'type', 'topic')
    list_filter = ('type', 'topic')
    search_fields = ('text',)
    actions = [export_as_csv]

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('email', 'subject', 'created_at')
    search_fields = ('email', 'subject', 'message')
    list_filter = ('created_at',)
    actions = [export_as_csv]
