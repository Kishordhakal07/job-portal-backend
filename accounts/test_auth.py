import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from accounts.models import OTP

User = get_user_model()
pytestmark = pytest.mark.django_db


def test_register_creates_unverified_user_and_sends_otp(api_client, mailoutbox):
    response = api_client.post(reverse('register'), {
        'email': 'new@example.com',
        'password': 'testpass123',
        'role': 'job_seeker',
    }, format='json')

    assert response.status_code == 201
    assert 'password' not in response.data

    user = User.objects.get(email='new@example.com')
    assert user.is_verified is False
    assert OTP.objects.filter(user=user, purpose=OTP.Purpose.REGISTRATION).count() == 1
    assert len(mailoutbox) == 1


def test_unverified_user_cannot_log_in(api_client, make_user):
    make_user('unverified@example.com', 'job_seeker', verified=False)

    response = api_client.post(reverse('login'), {
        'email': 'unverified@example.com',
        'password': 'testpass123',
    }, format='json')

    assert response.status_code == 400


def test_login_returns_access_token_and_httponly_refresh_cookie(api_client, make_user):
    make_user('ok@example.com', 'job_seeker')

    response = api_client.post(reverse('login'), {
        'email': 'ok@example.com',
        'password': 'testpass123',
    }, format='json')

    assert response.status_code == 200
    assert 'access' in response.data
    assert 'refresh' not in response.data
    assert response.cookies['refresh_token']['httponly']


def login_as(client, email='ok@example.com'):
    return client.post(reverse('login'), {
        'email': email, 'password': 'testpass123',
    }, format='json')


def test_refresh_restores_session_and_rotates_the_cookie(api_client, make_user):
    make_user('ok@example.com', 'job_seeker')
    old_cookie = login_as(api_client).cookies['refresh_token'].value

    response = api_client.post(reverse('refresh'))

    assert response.status_code == 200
    assert 'access' in response.data
    assert response.cookies['refresh_token'].value != old_cookie
    assert response.cookies['refresh_token']['httponly']


def test_refresh_without_a_cookie_is_401(api_client):
    response = api_client.post(reverse('refresh'))
    assert response.status_code == 401


def test_a_used_refresh_token_cannot_be_reused(api_client, make_user):
    make_user('ok@example.com', 'job_seeker')
    old_cookie = login_as(api_client).cookies['refresh_token'].value
    api_client.post(reverse('refresh'))          # rotates and blacklists the old token

    api_client.cookies['refresh_token'] = old_cookie
    response = api_client.post(reverse('refresh'))

    assert response.status_code == 401


def test_logout_revokes_the_refresh_token(api_client, make_user):
    user = make_user('ok@example.com', 'job_seeker')
    cookie = login_as(api_client).cookies['refresh_token'].value

    api_client.force_authenticate(user=user)
    assert api_client.post(reverse('logout')).status_code == 200
    api_client.force_authenticate(user=None)

    api_client.cookies['refresh_token'] = cookie
    assert api_client.post(reverse('refresh')).status_code == 401