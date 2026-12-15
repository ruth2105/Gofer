import hmac
import json
from datetime import datetime, timezone as datetime_timezone

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import (
    OpportunitySourceRecord,
    TelegramAnnouncementDraft,
    TelegramSubmissionEvent,
)
from .services.telegram_intake import extract_opportunity_data


MAX_TELEGRAM_UPDATE_BYTES = 64 * 1024
MAX_TELEGRAM_MESSAGE_LENGTH = 20_000
SUPPORTED_MEDIA_FIELDS = (
    'photo',
    'document',
    'video',
    'animation',
    'audio',
    'voice',
    'video_note',
)


def _message_metadata(message):
    entities = message.get('entities') or message.get('caption_entities') or []
    safe_entities = []
    for entity in entities[:100] if isinstance(entities, list) else []:
        if not isinstance(entity, dict):
            continue
        safe_entity = {'type': entity.get('type', '')}
        if entity.get('type') == 'text_link' and isinstance(entity.get('url'), str):
            safe_entity['url'] = entity['url'][:2000]
        safe_entities.append(safe_entity)

    attachments = []
    for media_type in SUPPORTED_MEDIA_FIELDS:
        media = message.get(media_type)
        if media:
            attachments.append({
                'type': media_type,
                'file_name': (
                    media.get('file_name', '')[:255]
                    if isinstance(media, dict) else ''
                ),
            })

    forward_origin = message.get('forward_origin')
    forwarded_from = {}
    if isinstance(forward_origin, dict):
        forwarded_from['type'] = str(forward_origin.get('type', ''))[:40]
        if type(forward_origin.get('date')) is int:
            forwarded_from['date'] = forward_origin['date']
        chat = forward_origin.get('chat')
        if isinstance(chat, dict):
            username = chat.get('username')
            message_id = forward_origin.get('message_id')
            if isinstance(username, str):
                forwarded_from['channel_username'] = username[:100]
            if type(message_id) is int:
                forwarded_from['message_id'] = message_id
    elif isinstance(message.get('forward_from_chat'), dict):
        forwarded_chat = message['forward_from_chat']
        username = forwarded_chat.get('username')
        if isinstance(username, str):
            forwarded_from['channel_username'] = username[:100]
        if type(message.get('forward_from_message_id')) is int:
            forwarded_from['message_id'] = message['forward_from_message_id']

    return {
        'entities': safe_entities,
        'attachments': attachments,
        'forwarded_from': forwarded_from,
    }


def _invalidate_linked_listing(draft):
    if draft.opportunity_id:
        if draft.opportunity.is_published:
            draft.opportunity.is_published = False
            draft.opportunity.save(update_fields=['is_published', 'updated_at'])
        OpportunitySourceRecord.objects.filter(
            opportunity_id=draft.opportunity_id,
            verification_status='VERIFIED',
        ).update(
            verification_status='NEEDS_REVIEW',
            verified_at=None,
            verified_by=None,
        )
    if draft.scholarship_id:
        if draft.scholarship.is_published:
            draft.scholarship.is_published = False
            draft.scholarship.save(update_fields=['is_published', 'updated_at'])
        OpportunitySourceRecord.objects.filter(
            scholarship_id=draft.scholarship_id,
            verification_status='VERIFIED',
        ).update(
            verification_status='NEEDS_REVIEW',
            verified_at=None,
            verified_by=None,
        )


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

    message = update.get('channel_post') or update.get('edited_channel_post')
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
    try:
        configured_channel_id = int(
            str(getattr(settings, 'TELEGRAM_CHANNEL_ID', '')).strip()
        )
    except (TypeError, ValueError):
        configured_channel_id = 0
    if not -9_223_372_036_854_775_808 <= configured_channel_id < 0:
        return JsonResponse(
            {'detail': 'Telegram channel ID is not configured.'},
            status=503,
        )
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
    if chat_id != configured_channel_id:
        return JsonResponse({'ok': True, 'accepted': False})

    message_text = message.get('text') or message.get('caption') or ''
    if not isinstance(message_text, str):
        return JsonResponse({'detail': 'Message text must be a string.'}, status=400)
    if len(message_text) > MAX_TELEGRAM_MESSAGE_LENGTH:
        return JsonResponse({'detail': 'Message text is too long.'}, status=413)
    metadata = _message_metadata(message)
    if not message_text.strip() and not metadata['attachments']:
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
    with transaction.atomic():
        draft, created = TelegramAnnouncementDraft.objects.get_or_create(
            telegram_chat_id=chat_id,
            telegram_message_id=message_id,
            defaults={
                'telegram_update_id': update_id,
                'channel_username': channel_username,
                'message_date': message_date,
                'announcement_url': announcement_url,
                'message_text': message_text,
                'message_metadata': metadata,
            },
        )
        if created:
            extracted_data, missing_information = extract_opportunity_data(
                message_text,
                metadata['entities'],
            )
            draft.extracted_data = extracted_data
            draft.missing_information = missing_information
            draft.save(update_fields=[
                'extracted_data',
                'missing_information',
                'updated_at',
            ])
            TelegramSubmissionEvent.objects.create(
                submission=draft,
                action='RECEIVED',
                details={'attachment_count': len(metadata['attachments'])},
            )
            TelegramSubmissionEvent.objects.create(
                submission=draft,
                action='EXTRACTED',
                details={'missing_information': missing_information},
            )
        elif draft.message_text != message_text or draft.message_metadata != metadata:
            was_published = draft.status == 'PUBLISHED'
            _invalidate_linked_listing(draft)
            if was_published:
                TelegramSubmissionEvent.objects.create(
                    submission=draft,
                    action='UNPUBLISHED',
                    details={'reason': 'Telegram channel post was edited.'},
                )
            extracted_data, missing_information = extract_opportunity_data(
                message_text,
                metadata['entities'],
            )
            draft.telegram_update_id = update_id
            draft.channel_username = channel_username
            draft.message_date = message_date
            draft.announcement_url = announcement_url
            draft.message_text = message_text
            draft.message_metadata = metadata
            draft.extracted_data = extracted_data
            draft.missing_information = missing_information
            draft.verification_status = 'NEEDS_REVIEW'
            draft.verification_evidence = []
            draft.official_source_url = ''
            draft.official_application_url = ''
            draft.duplicate_opportunity = None
            draft.duplicate_scholarship = None
            draft.processing_status = 'PENDING'
            draft.processing_started_at = None
            draft.processed_at = None
            draft.last_processing_error = ''
            draft.status = 'PENDING'
            draft.reviewed_by = None
            draft.reviewed_at = None
            draft.approved_by = None
            draft.approved_at = None
            draft.save()
            TelegramSubmissionEvent.objects.create(
                submission=draft,
                action='EDITED',
                details={'telegram_update_id': update_id},
            )
        else:
            draft.telegram_update_id = update_id
            draft.message_date = message_date
            draft.save(update_fields=['telegram_update_id', 'message_date', 'updated_at'])

    return JsonResponse({
        'ok': True,
        'accepted': True,
        'created': created,
        'draft_id': str(draft.pk),
    })
