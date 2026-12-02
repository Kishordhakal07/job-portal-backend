from django.urls import path
from .views import ApplicationListCreateView, JobApplicantsView

urlpatterns = [
    path('', ApplicationListCreateView.as_view(), name='application-list-create'),
    path('job/<int:job_id>/', JobApplicantsView.as_view(), name='job-applicants'),
]