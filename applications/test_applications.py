from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import JobSeekerProfile
from applications.models import Application
from jobs.models import Job

pytestmark = pytest.mark.django_db

LIST_URL = 'application-list-create'


def make_seeker(make_user, email):
    user = make_user(email, 'job_seeker')
    JobSeekerProfile.objects.create(user=user)
    return user


def apply(client, job, **extra):
    return client.post(reverse(LIST_URL), {'job': job.pk, **extra}, format='json')


# ---------- who can apply ----------

def test_anonymous_cannot_apply(api_client, company_user, make_job):
    job = make_job(company_user.company_profile)
    assert apply(api_client, job).status_code == 401


def test_company_cannot_apply(company_client, company_user, make_job):
    job = make_job(company_user.company_profile)
    assert apply(company_client, job).status_code == 403


def test_seeker_can_apply_and_cannot_choose_their_own_status(seeker_client, seeker, company_user, make_job):
    job = make_job(company_user.company_profile)

    response = apply(seeker_client, job, cover_letter='Hire me', status='accepted')

    assert response.status_code == 201
    application = Application.objects.get(job=job)
    assert application.applicant == seeker.job_seeker_profile
    assert application.status == Application.Status.PENDING


def test_seeker_without_a_profile_can_still_apply(make_user, auth_client, company_user, make_job):
    user = make_user('noprofile@example.com', 'job_seeker')
    job = make_job(company_user.company_profile)

    response = apply(auth_client(user), job)

    assert response.status_code == 201
    assert JobSeekerProfile.objects.filter(user=user).exists()


# ---------- rules about the job ----------

def test_cannot_apply_twice(seeker_client, company_user, make_job):
    job = make_job(company_user.company_profile)

    first = apply(seeker_client, job)
    second = apply(seeker_client, job)

    assert first.status_code == 201
    assert second.status_code == 400
    assert Application.objects.filter(job=job).count() == 1


def test_cannot_apply_to_archived_job(seeker_client, company_user, make_job):
    job = make_job(company_user.company_profile, status=Job.Status.ARCHIVED)

    response = apply(seeker_client, job)

    assert response.status_code == 400
    assert Application.objects.count() == 0


def test_cannot_apply_after_deadline(seeker_client, company_user, make_job):
    job = make_job(company_user.company_profile,
                   due_date=timezone.localdate() - timedelta(days=1))

    response = apply(seeker_client, job)

    assert response.status_code == 400
    assert Application.objects.count() == 0


def test_cannot_apply_to_a_job_that_does_not_exist(seeker_client):
    response = seeker_client.post(reverse(LIST_URL), {'job': 99999}, format='json')
    assert response.status_code == 400


def test_database_itself_rejects_duplicate_applications(seeker, company_user, make_job):
    job = make_job(company_user.company_profile)
    Application.objects.create(job=job, applicant=seeker.job_seeker_profile)

    with pytest.raises(IntegrityError), transaction.atomic():
        Application.objects.create(job=job, applicant=seeker.job_seeker_profile)


# ---------- what a seeker can see ----------

def test_seeker_sees_only_their_own_applications(
    seeker, seeker_client, make_user, auth_client, company_user, make_job
):
    job = make_job(company_user.company_profile)
    other = make_seeker(make_user, 'other@example.com')
    Application.objects.create(job=job, applicant=seeker.job_seeker_profile)
    Application.objects.create(job=job, applicant=other.job_seeker_profile)

    mine = seeker_client.get(reverse(LIST_URL))
    theirs = auth_client(other).get(reverse(LIST_URL))

    assert mine.data['count'] == 1
    assert theirs.data['count'] == 1
    assert mine.data['results'][0]['id'] != theirs.data['results'][0]['id']


def test_seeker_still_sees_application_after_job_is_archived(
    seeker, seeker_client, company_user, make_job
):
    job = make_job(company_user.company_profile)
    Application.objects.create(job=job, applicant=seeker.job_seeker_profile)
    job.status = Job.Status.ARCHIVED
    job.save()

    response = seeker_client.get(reverse(LIST_URL))

    assert response.data['count'] == 1
    assert response.data['results'][0]['job_status'] == 'archived'


# ---------- what a company can see ----------

def test_company_sees_applicants_for_its_own_job(
    seeker, company_client, company_user, make_job
):
    job = make_job(company_user.company_profile)
    seeker.job_seeker_profile.skills.create(name='Python')
    Application.objects.create(job=job, applicant=seeker.job_seeker_profile,
                               cover_letter='Hello')

    response = company_client.get(reverse('job-applicants', args=[job.pk]))

    assert response.status_code == 200
    assert response.data['count'] == 1
    row = response.data['results'][0]
    assert row['applicant_email'] == 'seeker@example.com'
    assert row['skills'] == ['Python']
    assert row['cover_letter'] == 'Hello'


def test_other_company_cannot_see_applicants(
    seeker, company_user, make_company, make_job, auth_client
):
    job = make_job(company_user.company_profile)
    Application.objects.create(job=job, applicant=seeker.job_seeker_profile)
    intruder = auth_client(make_company('other@example.com', 'Other Co'))

    response = intruder.get(reverse('job-applicants', args=[job.pk]))

    assert response.status_code == 403


def test_job_seeker_cannot_see_applicants(seeker_client, company_user, make_job):
    job = make_job(company_user.company_profile)
    response = seeker_client.get(reverse('job-applicants', args=[job.pk]))
    assert response.status_code == 403


def test_applicants_of_unknown_job_is_404(company_client):
    response = company_client.get(reverse('job-applicants', args=[99999]))
    assert response.status_code == 404


def test_applicant_list_does_not_run_queries_per_applicant(
    company_client, company_user, make_job, make_user, django_assert_max_num_queries
):
    job = make_job(company_user.company_profile)
    for i in range(6):
        applicant = make_seeker(make_user, f'applicant{i}@example.com')
        applicant.job_seeker_profile.skills.create(name=f'Skill {i}')
        Application.objects.create(job=job, applicant=applicant.job_seeker_profile)

    with django_assert_max_num_queries(8):
        company_client.get(reverse('job-applicants', args=[job.pk]))