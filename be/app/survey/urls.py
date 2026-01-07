from django.urls import path
from .views import StartSurveyView, SubmitSurveyView, ContactMessageView, SaveDemographicsView, LotteryParticipationView

urlpatterns = [
    path('start/', StartSurveyView.as_view(), name='start-survey'),
    path('demographics/', SaveDemographicsView.as_view(), name='save-demographics'),
    path('submit/', SubmitSurveyView.as_view(), name='submit-survey'),
    path('contact/', ContactMessageView.as_view(), name='contact-message'),
    path('lottery/', LotteryParticipationView.as_view(), name='lottery-participation'),
]
