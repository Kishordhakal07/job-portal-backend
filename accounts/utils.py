from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import OTP

OTP_RESEND_COOLDOWN = timedelta(seconds=60)


def create_and_send_otp(user, purpose):
    # Only one live code per user and purpose: retire any earlier ones
    OTP.objects.filter(user=user, purpose=purpose, is_used=False).update(is_used=True)

    code = OTP.generate_code()
    OTP.objects.create(user=user, code=code, purpose=purpose)

    send_mail(
        'Your Job Portal Verification Code',
        f'Your OTP code is: {code}\n\nThis code expires in 10 minutes.',
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )


def can_receive_otp(user, purpose):
    if not user.is_active:
        return False
    if purpose == OTP.Purpose.REGISTRATION and user.is_verified:
        return False

    latest = (
        OTP.objects.filter(user=user, purpose=purpose)
        .order_by('-created_at')
        .first()
    )
    if latest and timezone.now() - latest.created_at < OTP_RESEND_COOLDOWN:
        return False
    return True