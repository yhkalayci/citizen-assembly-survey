from django.urls import path
from .views import StartSurveyView, SubmitSurveyView, ContactMessageView

urlpatterns = [
    path('start/', StartSurveyView.as_view(), name='start-survey'),
    path('submit/', SubmitSurveyView.as_view(), name='submit-survey'),
    path('contact/', ContactMessageView.as_view(), name='contact-message'),
]
