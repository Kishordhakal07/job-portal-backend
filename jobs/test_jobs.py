from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from jobs.models import Job

pytestmark = pytest.mark.django_db


def future(days=30):
    return (timezone.localdate() + timedelta(days=days)).isoformat()


def titles(response):
    return [job['title'] for job in response.data['results']]


# ---------- creating ----------

def test_anonymous_cannot_create_job(api_client):
    response = api_client.post(reverse('job-list-create'), {}, format='json')
    assert response.status_code == 401


def test_job_seeker_cannot_create_job(seeker_client):
    response = seeker_client.post(reverse('job-list-create'), {
        'title': 'Dev', 'description': 'x', 'work_type': 'wfh', 'due_date': future(),
    }, format='json')
    assert response.status_code == 403


def test_company_creates_job_owned_by_itself(company_client, company_user):
    response = company_client.post(reverse('job-list-create'), {
        'title': 'Dev', 'description': 'x', 'work_type': 'wfh',
        'due_date': future(), 'categories': ['Engineering'],
        'status': 'archived',   # a client trying to cheat
    }, format='json')

    assert response.status_code == 201
    job = Job.objects.get(pk=response.data['id'])
    assert job.company == company_user.company_profile
    assert job.status == Job.Status.ACTIVE
    assert [c.name for c in job.categories.all()] == ['Engineering']


# ---------- ownership ----------

def test_other_company_cannot_edit_job(company_user, make_company, make_job, auth_client):
    job = make_job(company_user.company_profile, title='Original')
    intruder = auth_client(make_company('other@example.com', 'Other Co'))

    response = intruder.patch(
        reverse('job-detail', args=[job.pk]), {'title': 'Hacked'}, format='json'
    )

    assert response.status_code == 403
    job.refresh_from_db()
    assert job.title == 'Original'


def test_other_company_cannot_archive_job(company_user, make_company, make_job, auth_client):
    job = make_job(company_user.company_profile)
    intruder = auth_client(make_company('other@example.com', 'Other Co'))

    response = intruder.post(reverse('job-archive', args=[job.pk]))

    assert response.status_code == 403
    job.refresh_from_db()
    assert job.status == Job.Status.ACTIVE


def test_job_cannot_be_hard_deleted(company_client, company_user, make_job):
    job = make_job(company_user.company_profile)
    response = company_client.delete(reverse('job-detail', args=[job.pk]))
    assert response.status_code == 405
    assert Job.objects.filter(pk=job.pk).exists()


# ---------- archiving ----------

def test_owner_can_archive_job_once(company_client, company_user, make_job):
    job = make_job(company_user.company_profile)
    url = reverse('job-archive', args=[job.pk])

    first = company_client.post(url)
    second = company_client.post(url)

    assert first.status_code == 200
    assert first.data['status'] == 'archived'
    assert second.status_code == 400


def test_owner_still_sees_archived_job(company_client, company_user, make_job):
    job = make_job(company_user.company_profile, status=Job.Status.ARCHIVED)
    response = company_client.get(reverse('job-detail', args=[job.pk]))
    assert response.status_code == 200
    assert response.data['status'] == 'archived'


# ---------- public listing ----------

def test_public_list_needs_no_login_and_shows_active_jobs(api_client, company_user, make_job):
    make_job(company_user.company_profile, title='Visible')
    response = api_client.get(reverse('job-public-list'))
    assert response.status_code == 200
    assert titles(response) == ['Visible']


def test_public_list_hides_archived_and_expired_jobs(api_client, company_user, make_job):
    profile = company_user.company_profile
    make_job(profile, title='Visible')
    make_job(profile, title='Archived', status=Job.Status.ARCHIVED)
    make_job(profile, title='Expired', due_date=timezone.localdate() - timedelta(days=1))

    response = api_client.get(reverse('job-public-list'))

    assert titles(response) == ['Visible']


def test_public_list_filters(api_client, company_user, make_job):
    profile = company_user.company_profile
    remote = make_job(profile, title='Remote React Dev', work_type='wfh',
                      description='We use React.', salary_max=5000, currency='usd')
    office = make_job(profile, title='Office Designer', work_type='wfo',
                      salary_max=70000, currency='npr')
    office.categories.create(name='Design')
    url = reverse('job-public-list')

    assert titles(api_client.get(url, {'work_type': 'wfh'})) == ['Remote React Dev']
    assert titles(api_client.get(url, {'category': 'design'})) == ['Office Designer']
    assert titles(api_client.get(url, {'search': 'react'})) == ['Remote React Dev']
    assert titles(api_client.get(url, {'min_salary': 60000, 'currency': 'npr'})) == ['Office Designer']


def test_public_list_ordering(api_client, company_user, make_job):
    profile = company_user.company_profile
    make_job(profile, title='Later', due_date=timezone.localdate() + timedelta(days=20))
    make_job(profile, title='Sooner', due_date=timezone.localdate() + timedelta(days=5))

    response = api_client.get(reverse('job-public-list'), {'ordering': 'due_date'})

    assert titles(response) == ['Sooner', 'Later']


def test_public_list_does_not_run_a_query_per_job(
    api_client, company_user, make_job, django_assert_max_num_queries
):
    for i in range(8):
        job = make_job(company_user.company_profile, title=f'Job {i}')
        job.categories.create(name=f'Category {i}')

    with django_assert_max_num_queries(5):
        api_client.get(reverse('job-public-list'))



# ---------- validation ----------

def job_payload(**overrides):
    data = {'title': 'Dev', 'description': 'x', 'work_type': 'wfh', 'due_date': future()}
    data.update(overrides)
    return data


def test_cannot_create_job_with_past_due_date(company_client):
    past = (timezone.localdate() - timedelta(days=1)).isoformat()
    response = company_client.post(
        reverse('job-list-create'), job_payload(due_date=past), format='json'
    )
    assert response.status_code == 400
    assert 'due_date' in response.data


def test_salary_min_cannot_exceed_salary_max(company_client):
    response = company_client.post(reverse('job-list-create'), job_payload(
        salary_min='90000', salary_max='50000', currency='npr'
    ), format='json')
    assert response.status_code == 400
    assert 'salary_min' in response.data


def test_salary_requires_a_currency(company_client):
    response = company_client.post(reverse('job-list-create'), job_payload(
        salary_min='1000', salary_max='2000'
    ), format='json')
    assert response.status_code == 400
    assert 'currency' in response.data


def test_patching_salary_min_above_existing_max_is_rejected(company_client, company_user, make_job):
    job = make_job(company_user.company_profile, salary_min=1000, salary_max=2000, currency='usd')

    response = company_client.patch(
        reverse('job-detail', args=[job.pk]), {'salary_min': '5000'}, format='json'
    )

    assert response.status_code == 400


def test_company_without_a_profile_can_still_post_and_list_jobs(make_user, auth_client):
    user = make_user('fresh@example.com', 'company')   # note: no CompanyProfile
    client = auth_client(user)

    created = client.post(reverse('job-list-create'), job_payload(), format='json')
    listed = client.get(reverse('job-list-create'))

    assert created.status_code == 201
    assert listed.status_code == 200
    assert listed.data['count'] == 1


# ---------- public detail ----------

def test_public_detail_shows_open_job_without_login(api_client, company_user, make_job):
    job = make_job(company_user.company_profile, title='Open Role')
    response = api_client.get(reverse('job-public-detail', args=[job.pk]))
    assert response.status_code == 200
    assert response.data['title'] == 'Open Role'


def test_public_detail_hides_archived_job(api_client, company_user, make_job):
    job = make_job(company_user.company_profile, status=Job.Status.ARCHIVED)
    assert api_client.get(reverse('job-public-detail', args=[job.pk])).status_code == 404


def test_public_detail_hides_expired_job(api_client, company_user, make_job):
    job = make_job(company_user.company_profile,
                   due_date=timezone.localdate() - timedelta(days=1))
    assert api_client.get(reverse('job-public-detail', args=[job.pk])).status_code == 404