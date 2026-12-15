import json
import os
import re
from http.client import HTTPException
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from decouple import config
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


TELEGRAM_API_URL = 'https://api.telegram.org'
TELEGRAM_WEBHOOK_PATH = '/api/v1/integrations/telegram/webhook/'
INTEGRATION_SETTINGS_MODULE = 'config.settings.integration'
REQUIRED_CHANNEL_UPDATES = {'channel_post', 'edited_channel_post'}
MAX_RESPONSE_BYTES = 64 * 1024
REQUEST_TIMEOUT_SECONDS = 5


def assert_safe_telegram_readiness_settings():
    if os.environ.get('DJANGO_SETTINGS_MODULE') != INTEGRATION_SETTINGS_MODULE:
        raise ImproperlyConfigured(
            'Run Telegram readiness with config.settings.integration.'
        )

    databases = settings.DATABASES
    default_database = databases.get('default', {})
    if (
        len(databases) != 1
        or default_database.get('ENGINE') != 'django.db.backends.sqlite3'
        or default_database.get('NAME') != ':memory:'
    ):
        raise ImproperlyConfigured(
            'Telegram readiness requires a single in-memory SQLite database.'
        )


def _read_telegram_api(token, method, parameters=None):
    try:
        data = urlencode(parameters).encode('ascii') if parameters else None
        request = Request(
            f'{TELEGRAM_API_URL}/bot{token}/{method}',
            data=data,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
        )
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            if getattr(response, 'status', 200) != 200:
                return None
            body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            return None
        payload = json.loads(body.decode('utf-8'))
    except (
        OSError,
        URLError,
        TimeoutError,
        ValueError,
        UnicodeDecodeError,
        HTTPException,
    ):
        return None
    if not isinstance(payload, dict) or payload.get('ok') is not True:
        return None
    result = payload.get('result')
    return result if isinstance(result, dict) else None


def _configured_channel_id():
    try:
        channel_id = int(str(getattr(settings, 'TELEGRAM_CHANNEL_ID', '')).strip())
    except (TypeError, ValueError):
        return None
    return (
        channel_id
        if -9_223_372_036_854_775_808 <= channel_id < 0
        else None
    )


def _configured_webhook_url():
    value = config('TELEGRAM_WEBHOOK_URL', default='').strip()
    if not value or any(ord(character) <= 32 for character in value):
        return ''
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return ''
    if (
        parts.scheme != 'https'
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.path != TELEGRAM_WEBHOOK_PATH
        or parts.query
        or parts.fragment
        or (port is not None and not 1 <= port <= 65535)
    ):
        return ''
    return value


def _configured_secret():
    secret = getattr(settings, 'TELEGRAM_WEBHOOK_SECRET', '')
    return isinstance(secret, str) and bool(
        re.fullmatch(r'[A-Za-z0-9_-]{1,256}', secret)
    )


def telegram_readiness():
    """Return sanitized local and read-only Telegram configuration checks."""
    token = config('TELEGRAM_BOT_TOKEN', default='').strip()
    configured_username = str(
        getattr(settings, 'TELEGRAM_CHANNEL_USERNAME', '')
    ).strip().lstrip('@').casefold()
    expected_username = 'goferscholars'
    channel_id = _configured_channel_id()
    webhook_url = _configured_webhook_url()
    brave_key = str(
        getattr(settings, 'TELEGRAM_SEARCH_API_KEY', '')
    ).strip()

    checks = {
        'bot_token_configured': bool(token),
        'webhook_secret_valid': _configured_secret(),
        'channel_username_correct': configured_username == expected_username,
        'channel_id_configured': channel_id is not None,
        'webhook_url_valid': bool(webhook_url),
        'brave_key_configured': bool(brave_key),
        'telegram_api_available': None,
        'bot_identity_confirmed': None,
        'channel_identity_confirmed': None,
        'bot_is_channel_admin': None,
        'webhook_matches_configured_url': None,
        'channel_post_updates_enabled': None,
    }

    if token:
        bot = _read_telegram_api(token, 'getMe')
        checks['telegram_api_available'] = bot is not None
        if bot is not None:
            bot_id = bot.get('id')
            checks['bot_identity_confirmed'] = (
                bot.get('is_bot') is True
            and isinstance(bot.get('username'), str)
            and bot['username'].casefold() == 'goferexam_bot'
            )
            webhook = _read_telegram_api(token, 'getWebhookInfo')
            if webhook is not None:
                checks['webhook_matches_configured_url'] = (
                    bool(webhook_url) and webhook.get('url') == webhook_url
                )
                allowed_updates = webhook.get('allowed_updates')
                if allowed_updates is None:
                    checks['channel_post_updates_enabled'] = True
                elif isinstance(allowed_updates, list):
                    checks['channel_post_updates_enabled'] = (
                        not allowed_updates
                        or REQUIRED_CHANNEL_UPDATES.issubset(allowed_updates)
                    )
                else:
                    checks['channel_post_updates_enabled'] = False

            if (
                checks['bot_identity_confirmed']
                and checks['channel_username_correct']
                and channel_id is not None
            ):
                channel = _read_telegram_api(
                    token,
                    'getChat',
                    {'chat_id': f'@{expected_username}'},
                )
                channel_matches = (
                    channel is not None
                    and channel.get('type') == 'channel'
                    and isinstance(channel.get('username'), str)
                    and channel['username'].casefold()
                    == expected_username
                    and channel.get('id') == channel_id
                )
                checks['channel_identity_confirmed'] = channel_matches
                if channel_matches and type(bot_id) is int:
                    member = _read_telegram_api(
                        token,
                        'getChatMember',
                        {'chat_id': channel_id, 'user_id': bot_id},
                    )
                    checks['bot_is_channel_admin'] = (
                        member is not None
                        and member.get('status') in ('creator', 'administrator')
                        and isinstance(member.get('user'), dict)
                        and member['user'].get('id') == bot_id
                    )

    checks['ready'] = all(
        value is True
        for key, value in checks.items()
        if key != 'ready'
    )
    return checks
