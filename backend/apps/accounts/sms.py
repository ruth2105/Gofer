"""Minimal Twilio SMS transport without logging credentials or message contents."""

import base64
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


class SMSConfigurationError(Exception):
    """Raised when Twilio is not configured for outbound SMS."""


class SMSDeliveryError(Exception):
    """Raised when Twilio does not accept an outbound SMS."""


def is_valid_twilio_sender(value):
    return bool(
        re.fullmatch(r'\+[1-9]\d{7,14}', value)
        or re.fullmatch(r'(?=.*[A-Za-z])[A-Za-z0-9 ]{3,11}', value)
    )


def is_alphanumeric_twilio_sender(value):
    return bool(re.fullmatch(r'(?=.*[A-Za-z])[A-Za-z0-9 ]{3,11}', value))


def validate_twilio_configuration():
    account_sid = settings.TWILIO_ACCOUNT_SID.strip()
    auth_token = settings.TWILIO_AUTH_TOKEN.strip()
    from_number = settings.TWILIO_FROM_NUMBER.strip()
    if (
        not re.fullmatch(r'AC[0-9a-fA-F]{32}', account_sid)
        or not auth_token
        or '\r' in auth_token
        or '\n' in auth_token
        or not is_valid_twilio_sender(from_number)
    ):
        raise SMSConfigurationError
    return account_sid, auth_token, from_number


def send_twilio_sms(phone_number, message):
    account_sid, auth_token, from_number = validate_twilio_configuration()

    url = (
        'https://api.twilio.com/2010-04-01/Accounts/'
        f'{account_sid}/Messages.json'
    )
    credentials = base64.b64encode(
        f'{account_sid}:{auth_token}'.encode('utf-8')
    ).decode('ascii')
    request = Request(
        url,
        data=urlencode({
            'To': phone_number,
            'From': from_number,
            'Body': message,
        }).encode('utf-8'),
        headers={
            'Authorization': f'Basic {credentials}',
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json',
        },
        method='POST',
    )

    try:
        with urlopen(request, timeout=max(1, int(settings.SMS_TIMEOUT))) as response:
            if response.status != 201:
                raise SMSDeliveryError from None
            result = json.loads(response.read().decode('utf-8'))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError):
        raise SMSDeliveryError from None

    message_sid = result.get('sid') if isinstance(result, dict) else None
    if not isinstance(message_sid, str) or not re.fullmatch(
        r'SM[0-9a-fA-F]{32}',
        message_sid,
    ):
        raise SMSDeliveryError
    return message_sid
