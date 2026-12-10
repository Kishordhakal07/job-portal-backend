import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.models import CompanyProfile, JobSeekerProfile
from datetime import timedelta
from django.utils import timezone
from jobs.models import Job

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_user(db):
    def _make(email, role, password='testpass123', verified=True):
        return User.objects.create_user(
            email=email, password=password, role=role, is_verified=verified
        )
    return _make


@pytest.fixture
def seeker(make_user):
    user = make_user('seeker@example.com', 'job_seeker')
    JobSeekerProfile.objects.create(user=user)
    return user


@pytest.fixture
def company_user(make_user):
    user = make_user('company@example.com', 'company')
    CompanyProfile.objects.create(user=user, company_name='Acme')
    return user


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def seeker_client(seeker):
    return client_for(seeker)


@pytest.fixture
def company_client(company_user):
    return client_for(company_user)


@pytest.fixture
def auth_client():
    def _make(user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client
    return _make


@pytest.fixture
def make_company(make_user):
    def _make(email, name):
        user = make_user(email, 'company')
        CompanyProfile.objects.create(user=user, company_name=name)
        return user
    return _make


@pytest.fixture
def make_job(db):
    def _make(company_profile, **overrides):
        data = {
            'title': 'Backend Developer',
            'description': 'Build APIs.',
            'work_type': 'wfh',
            'due_date': timezone.localdate() + timedelta(days=30),
        }
        data.update(overrides)
        return Job.objects.create(company=company_profile, **data)
    return _make