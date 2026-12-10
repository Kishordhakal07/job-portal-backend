from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from accounts.models import OTP

User = get_user_model()
pytestmark = pytest.mark.django_db

REG = OTP.Purpose.REGISTRATION.value
RESET = OTP.Purpose.PASSWORD_RESET.value


def code_for(user, purpose):
    return OTP.objects.filter(user=user, purpose=purpose).latest('created_at').code


def age_otps(user, minutes):
    # created_at is auto_now_add, so the only way to backdate it is a queryset update
    OTP.objects.filter(user=user).update(created_at=timezone.now() - timedelta(minutes=minutes))


def resend(client, email, purpose=REG):
    return client.post(reverse('resend-otp'), {'email': email, 'purpose': purpose}, format='json')


def verify(client, email, code):
    return client.post(reverse('verify-otp'), {'email': email, 'code': code}, format='json')


def reset(client, email, code, password='brandnewpass1'):
    return client.post(reverse('reset-password'), {
        'email': email, 'code': code, 'new_password': password,
    }, format='json')


def login(client, email, password):
    return client.post(reverse('login'), {'email': email, 'password': password}, format='json')


# ---------- resend ----------

def test_resend_sends_a_code_to_an_unverified_user(api_client, make_user, mailoutbox):
    user = make_user('u@example.com', 'job_seeker', verified=False)

    response = resend(api_client, user.email)

    assert response.status_code == 200
    assert len(mailoutbox) == 1
    assert OTP.objects.filter(user=user, purpose=REG).count() == 1


def test_resend_is_throttled_by_the_cooldown(api_client, make_user, mailoutbox):
    user = make_user('u@example.com', 'job_seeker', verified=False)

    resend(api_client, user.email)
    second = resend(api_client, user.email)

    assert second.status_code == 200
    assert len(mailoutbox) == 1
    assert OTP.objects.filter(user=user).count() == 1


def test_resend_after_cooldown_retires_the_old_code(api_client, make_user, mailoutbox):
    user = make_user('u@example.com', 'job_seeker', verified=False)
    resend(api_client, user.email)
    old_pk = OTP.objects.get(user=user).pk
    age_otps(user, minutes=2)

    resend(api_client, user.email)

    assert len(mailoutbox) == 2
    assert OTP.objects.get(pk=old_pk).is_used is True
    assert OTP.objects.filter(user=user, is_used=False).count() == 1


def test_old_code_stops_working_and_new_code_works(api_client, make_user):
    user = make_user('u@example.com', 'job_seeker', verified=False)
    resend(api_client, user.email)
    old_code = code_for(user, REG)
    age_otps(user, minutes=2)
    resend(api_client, user.email)
    new_code = code_for(user, REG)

    assert verify(api_client, user.email, old_code).status_code == 400
    assert verify(api_client, user.email, new_code).status_code == 200


def test_resend_registration_code_to_verified_user_does_nothing(api_client, make_user, mailoutbox):
    user = make_user('v@example.com', 'job_seeker', verified=True)

    response = resend(api_client, user.email)

    assert response.status_code == 200
    assert len(mailoutbox) == 0
    assert OTP.objects.count() == 0


def test_resend_does_not_reveal_whether_an_account_exists(api_client, make_user, mailoutbox):
    make_user('real@example.com', 'job_seeker', verified=False)

    real = resend(api_client, 'real@example.com')
    ghost = resend(api_client, 'ghost@example.com')

    assert real.status_code == ghost.status_code == 200
    assert real.data == ghost.data
    assert len(mailoutbox) == 1


def test_resend_rejects_an_unknown_purpose(api_client):
    response = resend(api_client, 'a@example.com', purpose='hack')
    assert response.status_code == 400


# ---------- registration verification ----------

def test_register_verify_login_end_to_end(api_client):
    api_client.post(reverse('register'), {
        'email': 'new@example.com', 'password': 'testpass123', 'role': 'job_seeker',
    }, format='json')
    user = User.objects.get(email='new@example.com')

    assert login(api_client, 'new@example.com', 'testpass123').status_code == 400

    assert verify(api_client, user.email, code_for(user, REG)).status_code == 200
    user.refresh_from_db()
    assert user.is_verified is True

    assert login(api_client, 'new@example.com', 'testpass123').status_code == 200


def test_wrong_code_is_rejected(api_client, make_user):
    user = make_user('u@example.com', 'job_seeker', verified=False)
    OTP.objects.create(user=user, code='123456', purpose=REG)

    assert verify(api_client, user.email, '000000').status_code == 400
    user.refresh_from_db()
    assert user.is_verified is False


def test_expired_code_is_rejected(api_client, make_user):
    user = make_user('u@example.com', 'job_seeker', verified=False)
    OTP.objects.create(user=user, code='123456', purpose=REG)
    age_otps(user, minutes=11)

    assert verify(api_client, user.email, '123456').status_code == 400
    user.refresh_from_db()
    assert user.is_verified is False


def test_a_code_cannot_be_used_twice(api_client, make_user):
    user = make_user('u@example.com', 'job_seeker', verified=False)
    OTP.objects.create(user=user, code='123456', purpose=REG)

    assert verify(api_client, user.email, '123456').status_code == 200
    assert verify(api_client, user.email, '123456').status_code == 400


# ---------- password reset ----------

def test_password_reset_end_to_end(api_client, make_user):
    user = make_user('r@example.com', 'job_seeker')
    api_client.post(reverse('request-password-reset'), {'email': user.email}, format='json')

    response = reset(api_client, user.email, code_for(user, RESET), password='brandnewpass1')

    assert response.status_code == 200
    assert login(api_client, user.email, 'brandnewpass1').status_code == 200
    assert login(api_client, user.email, 'testpass123').status_code == 401


def test_registration_code_cannot_reset_a_password(api_client, make_user):
    user = make_user('r@example.com', 'job_seeker')
    OTP.objects.create(user=user, code='123456', purpose=REG)

    response = reset(api_client, user.email, '123456')

    assert response.status_code == 400
    user.refresh_from_db()
    assert user.check_password('testpass123')


def test_a_reset_code_cannot_be_used_twice(api_client, make_user):
    user = make_user('r@example.com', 'job_seeker')
    OTP.objects.create(user=user, code='123456', purpose=RESET)

    assert reset(api_client, user.email, '123456').status_code == 200
    assert reset(api_client, user.email, '123456', password='another1pass').status_code == 400