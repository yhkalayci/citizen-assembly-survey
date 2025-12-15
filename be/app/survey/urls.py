from django.urls import path
from .views import StartSurveyView, SubmitSurveyView, ContactMessageView, SaveDemographicsView

urlpatterns = [
    path('start/', StartSurveyView.as_view(), name='start-survey'),
    path('demographics/', SaveDemographicsView.as_view(), name='save-demographics'),
    path('submit/', SubmitSurveyView.as_view(), name='submit-survey'),
    path('contact/', ContactMessageView.as_view(), name='contact-message'),
]
