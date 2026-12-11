import hmac
import json
from datetime import datetime, timezone as datetime_timezone

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import TelegramAnnouncementDraft


MAX_TELEGRAM_UPDATE_BYTES = 64 * 1024
MAX_TELEGRAM_MESSAGE_LENGTH = 20_000


@csrf_exempt
@require_POST
def telegram_webhook(request):
    """Store announcements from the configured Telegram channel for review."""
    expected_secret = getattr(settings, 'TELEGRAM_WEBHOOK_SECRET', '')
    supplied_secret = request.headers.get(
        'X-Telegram-Bot-Api-Secret-Token',
        '',
    )
    if not expected_secret:
        return JsonResponse(
            {'detail': 'Telegram webhook is not configured.'},
            status=503,
        )
    if not hmac.compare_digest(supplied_secret, expected_secret):
        return JsonResponse({'detail': 'Invalid webhook secret.'}, status=403)
    try:
        content_length = int(request.META.get('CONTENT_LENGTH') or 0)
    except (TypeError, ValueError):
        return JsonResponse({'detail': 'Content-Length is invalid.'}, status=400)
    if content_length > MAX_TELEGRAM_UPDATE_BYTES:
        return JsonResponse({'detail': 'Update body is too large.'}, status=413)
    try:
        body = request.body
    except RequestDataTooBig:
        return JsonResponse({'detail': 'Update body is too large.'}, status=413)
    if len(body) > MAX_TELEGRAM_UPDATE_BYTES:
        return JsonResponse({'detail': 'Update body is too large.'}, status=413)

    try:
        update = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'detail': 'Request body must be valid JSON.'}, status=400)

    update_id = update.get('update_id') if isinstance(update, dict) else None
    if type(update_id) is not int or not 0 <= update_id <= 9_223_372_036_854_775_807:
        return JsonResponse({'detail': 'A Telegram update_id is required.'}, status=400)
    if TelegramAnnouncementDraft.objects.filter(
        telegram_update_id=update_id,
    ).exists():
        return JsonResponse({
            'ok': True,
            'accepted': True,
            'created': False,
        })

    message = update.get('channel_post')
    if not isinstance(message, dict):
        return JsonResponse({'ok': True, 'accepted': False})

    chat = message.get('chat')
    if not isinstance(chat, dict):
        return JsonResponse({'detail': 'Channel details are missing.'}, status=400)

    configured_channel = getattr(
        settings,
        'TELEGRAM_CHANNEL_USERNAME',
        '@goferscholars',
    ).strip().lstrip('@').casefold()
    received_channel = chat.get('username', '')
    if not isinstance(received_channel, str) or (
        received_channel.strip().lstrip('@').casefold() != configured_channel
    ):
        return JsonResponse({'ok': True, 'accepted': False})

    chat_id = chat.get('id')
    message_id = message.get('message_id')
    if (
        type(chat_id) is not int
        or not -9_223_372_036_854_775_808 <= chat_id
        <= 9_223_372_036_854_775_807
        or type(message_id) is not int
        or not 1 <= message_id <= 2_147_483_647
    ):
        return JsonResponse(
            {'detail': 'Telegram channel and message IDs are required.'},
            status=400,
        )

    message_text = message.get('text') or message.get('caption') or ''
    if not isinstance(message_text, str):
        return JsonResponse({'detail': 'Message text must be a string.'}, status=400)
    if len(message_text) > MAX_TELEGRAM_MESSAGE_LENGTH:
        return JsonResponse({'detail': 'Message text is too long.'}, status=413)
    if not message_text.strip():
        return JsonResponse({'ok': True, 'accepted': False})

    message_date = message.get('date')
    if message_date is not None:
        if type(message_date) is not int:
            return JsonResponse({'detail': 'Message date is invalid.'}, status=400)
        try:
            message_date = datetime.fromtimestamp(
                message_date,
                tz=datetime_timezone.utc,
            )
        except (OverflowError, OSError, ValueError):
            return JsonResponse({'detail': 'Message date is invalid.'}, status=400)

    channel_username = received_channel.strip().lstrip('@')
    announcement_url = (
        f'https://t.me/{channel_username}/{message_id}'
    )
    draft, created = TelegramAnnouncementDraft.objects.get_or_create(
        telegram_chat_id=chat_id,
        telegram_message_id=message_id,
        defaults={
            'telegram_update_id': update_id,
            'channel_username': channel_username,
            'message_date': message_date,
            'announcement_url': announcement_url,
            'message_text': message_text,
        },
    )
    if not created and draft.status == 'PENDING':
        draft.telegram_update_id = update_id
        draft.channel_username = channel_username
        draft.message_date = message_date
        draft.announcement_url = announcement_url
        draft.message_text = message_text
        draft.save(update_fields=[
            'telegram_update_id',
            'channel_username',
            'message_date',
            'announcement_url',
            'message_text',
            'updated_at',
        ])

    return JsonResponse({
        'ok': True,
        'accepted': True,
        'created': created,
        'draft_id': str(draft.pk),
    })
