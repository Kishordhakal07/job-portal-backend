from rest_framework import generics, permissions

from accounts.permissions import IsJobSeeker
from .models import Application
from .serializers import ApplicationSerializer
from django.shortcuts import get_object_or_404

from jobs.models import Job
from jobs.permissions import IsJobOwner
from accounts.permissions import IsCompany
from .serializers import ApplicationSerializer, CompanyApplicationSerializer


class ApplicationListCreateView(generics.ListCreateAPIView):
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated, IsJobSeeker]

    def get_queryset(self):
        return (
            Application.objects
            .filter(applicant__user=self.request.user)
            .select_related('job', 'job__company')
        )
class JobApplicantsView(generics.ListAPIView):
    serializer_class = CompanyApplicationSerializer
    permission_classes = [permissions.IsAuthenticated, IsCompany, IsJobOwner]

    def get_queryset(self):
        job = get_object_or_404(Job, pk=self.kwargs['job_id'])
        self.check_object_permissions(self.request, job)
        return (
            Application.objects
            .filter(job=job)
            .select_related('applicant__user')
            .prefetch_related('applicant__skills')
        )