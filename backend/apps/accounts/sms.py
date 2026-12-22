"""SMSHub transport without logging credentials or message contents."""

import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


SMSHUB_SMS_URL = 'https://api.smshub.et/api/sms'


class SMSConfigurationError(Exception):
    """Raised when SMSHub is not configured for outbound SMS."""


class SMSDeliveryError(Exception):
    """Raised when SMSHub does not accept an outbound SMS."""


def is_valid_smshub_api_key(value):
    return bool(
        isinstance(value, str)
        and re.fullmatch(r'sk_live_[\x21-\x7e]+', value)
    )


def validate_smshub_configuration():
    api_key = settings.SMSHUB_API_KEY.strip()
    if not is_valid_smshub_api_key(api_key):
        raise SMSConfigurationError
    return api_key


def send_smshub_sms(phone_number, message):
    api_key = validate_smshub_configuration()
    request = Request(
        SMSHUB_SMS_URL,
        data=json.dumps({
            'msisdn': phone_number,
            'text': message,
        }).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
        method='POST',
    )

    try:
        with urlopen(request, timeout=max(1, int(settings.SMS_TIMEOUT))) as response:
            if response.status != 200:
                raise SMSDeliveryError from None
            result = json.loads(response.read().decode('utf-8'))
    except (
        HTTPError,
        URLError,
        TimeoutError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ):
        raise SMSDeliveryError from None

    if not isinstance(result, dict) or result.get('status') != 'success':
        raise SMSDeliveryError
    data = result.get('data')
    if (
        not isinstance(data, dict)
        or data.get('message_status') != 'queued'
        or not isinstance(data.get('message_id'), str)
        or not re.fullmatch(r'[\x21-\x7e]{1,128}', data['message_id'])
    ):
        raise SMSDeliveryError
    return data['message_id']
