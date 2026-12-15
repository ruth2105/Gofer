from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from .models import Opportunity, OpportunitySourceRecord


def public_opportunities():
    today = timezone.localdate()
    queryset = Opportunity.objects.all().prefetch_related('source_records__source')
    source_is_valid = (
        Q(verification_status='VERIFIED')
        & Q(source_status='AVAILABLE')
        & Q(verified_at__isnull=False)
        & Q(verified_by__role__in=('ADMIN', 'SUPERADMIN'))
        & Q(source__is_active=True)
        & (
            Q(normalized_deadline__isnull=True)
            | Q(normalized_deadline__gte=today)
        )
    )
    source_matches_listing = (
        (
            Q(normalized_deadline=OuterRef('application_deadline'))
            | Q(
                normalized_deadline__isnull=True,
                opportunity__application_deadline__isnull=True,
            )
        )
        & Q(eligibility_scope=OuterRef('eligibility_scope'))
        & Q(eligible_nationalities=OuterRef('eligible_nationalities'))
        & Q(excluded_nationalities=OuterRef('excluded_nationalities'))
        & (
            Q(official_application_url=OuterRef('application_url'))
            | Q(official_source_url=OuterRef('application_url'))
            | Q(official_source_url=OuterRef('official_website'))
        )
    )
    valid_source_records = OpportunitySourceRecord.objects.filter(
        opportunity_id=OuterRef('pk'),
    ).filter(source_is_valid & source_matches_listing)
    invalid_source_records = OpportunitySourceRecord.objects.filter(
        opportunity_id=OuterRef('pk'),
    ).filter(~(source_is_valid & source_matches_listing))
    return (
        queryset.filter(
            is_published=True,
            status__in=('OPEN', 'UPCOMING'),
        )
        .filter(
            Q(application_deadline__isnull=True)
            | Q(application_deadline__gte=today)
        )
        .filter(Exists(valid_source_records))
        .filter(~Exists(invalid_source_records))
    )
