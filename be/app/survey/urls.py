from django.urls import path
from .views import StartSurveyView, SubmitSurveyView

urlpatterns = [
    path('start/', StartSurveyView.as_view(), name='start-survey'),
    path('submit/', SubmitSurveyView.as_view(), name='submit-survey'),
]
