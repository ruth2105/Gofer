"""Expiring, one-time phone OTP generation and verification."""

import logging
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from .models import PhoneVerificationChallenge, User
from .sms import (
    SMSConfigurationError,
    SMSDeliveryError,
    send_smshub_sms,
    validate_smshub_configuration,
)

logger = logging.getLogger(__name__)


class PhoneVerificationError(Exception):
    """Base class for expected phone-verification failures."""


class PhoneVerificationCooldownError(PhoneVerificationError):
    def __init__(self, retry_after):
        self.retry_after = retry_after


class PhoneVerificationRateLimitError(PhoneVerificationError):
    def __init__(self, retry_after):
        self.retry_after = retry_after


class PhoneVerificationDeliveryError(PhoneVerificationError):
    pass


class PhoneAlreadyVerifiedError(PhoneVerificationError):
    pass


def normalize_ethiopian_mobile(value):
    phone_number = re.sub(r'[\s().-]', '', value)
    if re.fullmatch(r'0[79]\d{8}', phone_number):
        phone_number = f'+251{phone_number[1:]}'
    elif re.fullmatch(r'251[79]\d{8}', phone_number):
        phone_number = f'+{phone_number}'

    if not re.fullmatch(r'\+251[79]\d{8}', phone_number):
        raise ValueError('Enter an Ethiopian mobile number in +251 format.')
    return phone_number


def send_phone_verification_code(user, phone_number):
    try:
        validate_smshub_configuration()
    except SMSConfigurationError as error:
        logger.error(
            'Phone verification SMS is not configured for user_id=%s exception_type=%s',
            user.pk,
            type(error).__name__,
        )
        raise PhoneVerificationDeliveryError from None

    now = timezone.now()
    otp = f'{secrets.randbelow(1_000_000):06d}'
    message = (
        f'Your Gofer Scholar verification code is {otp}. '
        'Use it to verify your phone. '
        f'Expires in {settings.PHONE_OTP_TTL_MINUTES} min. '
        "If you didn't request it, ignore this SMS."
    )

    with transaction.atomic():
        locked_user = User.objects.select_for_update().get(pk=user.pk)
        if (
            locked_user.phone_number == phone_number
            and locked_user.phone_verified_at is not None
        ):
            raise PhoneAlreadyVerifiedError

        if locked_user.phone_number != phone_number:
            locked_user.phone_number = phone_number
            locked_user.phone_verified_at = None
            locked_user.save(update_fields=(
                'phone_number',
                'phone_verified_at',
                'updated_at',
            ))

        challenge = (
            PhoneVerificationChallenge.objects.select_for_update()
            .filter(user=locked_user)
            .first()
        )
        if challenge is None:
            challenge = PhoneVerificationChallenge(user=locked_user)
            challenge.send_count = 0
            challenge.send_window_started_at = now
        else:
            cooldown_ends_at = challenge.last_sent_at + timedelta(
                seconds=settings.PHONE_OTP_RESEND_COOLDOWN_SECONDS
            )
            if cooldown_ends_at > now:
                raise PhoneVerificationCooldownError(
                    max(1, int((cooldown_ends_at - now).total_seconds()))
                )

            window_ends_at = challenge.send_window_started_at + timedelta(hours=1)
            if window_ends_at <= now:
                challenge.send_window_started_at = now
                challenge.send_count = 0
            elif challenge.send_count >= settings.PHONE_OTP_MAX_SENDS_PER_HOUR:
                raise PhoneVerificationRateLimitError(
                    max(1, int((window_ends_at - now).total_seconds()))
                )

        challenge.phone_number = phone_number
        challenge.otp_hash = make_password(otp)
        challenge.created_at = now
        challenge.expires_at = now + timedelta(
            minutes=settings.PHONE_OTP_TTL_MINUTES
        )
        challenge.last_sent_at = now
        challenge.send_count += 1
        challenge.failed_attempts = 0
        challenge.consumed_at = None
        challenge.provider_message_sid = ''
        challenge.save()
        challenge_id = challenge.pk

    try:
        message_sid = send_smshub_sms(phone_number, message)
    except (SMSConfigurationError, SMSDeliveryError) as error:
        logger.error(
            'Phone verification SMS was not accepted for user_id=%s exception_type=%s',
            user.pk,
            type(error).__name__,
        )
        raise PhoneVerificationDeliveryError from None

    PhoneVerificationChallenge.objects.filter(pk=challenge_id).update(
        provider_message_sid=message_sid,
    )
    logger.info(
        'Phone verification SMS accepted by provider for user_id=%s',
        user.pk,
    )
    return {
        'phone_number': phone_number,
        'expires_at': now + timedelta(minutes=settings.PHONE_OTP_TTL_MINUTES),
        'resend_cooldown_seconds': settings.PHONE_OTP_RESEND_COOLDOWN_SECONDS,
    }


@transaction.atomic
def verify_phone_code(user, code):
    locked_user = User.objects.select_for_update().get(pk=user.pk)
    if locked_user.phone_verified_at is not None:
        return 'already_verified'

    challenge = (
        PhoneVerificationChallenge.objects.select_for_update()
        .filter(user=locked_user)
        .first()
    )
    if challenge is None or challenge.consumed_at is not None:
        return 'invalid'
    if challenge.phone_number != locked_user.phone_number:
        return 'phone_changed'
    if challenge.expires_at <= timezone.now():
        return 'expired'
    if challenge.failed_attempts >= settings.PHONE_OTP_MAX_ATTEMPTS:
        return 'locked'

    if not check_password(code, challenge.otp_hash):
        challenge.failed_attempts += 1
        challenge.save(update_fields=('failed_attempts',))
        if challenge.failed_attempts >= settings.PHONE_OTP_MAX_ATTEMPTS:
            return 'locked'
        return 'invalid'

    now = timezone.now()
    locked_user.phone_verified_at = now
    locked_user.save(update_fields=('phone_verified_at', 'updated_at'))
    challenge.consumed_at = now
    challenge.otp_hash = ''
    challenge.save(update_fields=('consumed_at', 'otp_hash'))
    return 'verified'
