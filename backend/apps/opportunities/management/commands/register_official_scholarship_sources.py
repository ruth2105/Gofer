from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from apps.opportunities.models import OpportunitySource, normalize_url


OFFICIAL_SCHOLARSHIP_SOURCES = (
    {
        'name': 'Chevening Scholarships',
        'organization': 'Chevening',
        'base_url': 'https://www.chevening.org/scholarships/',
        'source_type': 'GOVERNMENT',
        'record_mode': 'PROGRAM_REFERENCE',
        'html_title_contains': 'Chevening Scholarships',
        'facts': {
            'provider': 'Chevening',
            'destination': 'United Kingdom',
            'degree_level': 'POSTGRADUATE',
            'scholarship_type': 'FULL',
            'funding_type': 'FULLY_FUNDED',
            'provider_type': 'GOVERNMENT',
        },
    },
    {
        'name': 'Erasmus Mundus Joint Masters',
        'organization': 'European Commission',
        'base_url': 'https://www.eacea.ec.europa.eu/node/253/rss_en',
        'source_type': 'GOVERNMENT',
        'collection_method': 'RSS',
        'record_mode': 'PROGRAM_REFERENCE',
        'source_url_field': 'id',
        'id_field': 'id',
        'program_url_field': 'link',
        'programme_categories_field': 'category',
        'facts': {
            'provider': 'European Education and Culture Executive Agency',
            'program_type': 'GENERAL',
            'provider_type': 'INTERNATIONAL_ORGANIZATION',
        },
    },
    {
        'name': 'Türkiye Scholarships Full-Time Programs',
        'organization': 'Türkiye Scholarships',
        'base_url': 'https://turkiyeburslari.gov.tr/fulltimeprograms',
        'source_type': 'GOVERNMENT',
        'record_mode': 'PROGRAM_REFERENCE',
        'html_title_contains': 'Full-Time Scholarships',
        'facts': {
            'provider': 'Türkiye Scholarships',
            'destination': 'Türkiye',
            'provider_type': 'GOVERNMENT',
        },
    },
    {
        'name': 'Japanese Government MEXT Scholarship',
        'organization': 'Japanese Government (MEXT)',
        'base_url': (
            'https://www.studyinjapan.go.jp/en/planning/scholarships/'
            'mext-scholarships/'
        ),
        'source_type': 'GOVERNMENT',
        'record_mode': 'PROGRAM_REFERENCE',
        'html_title_contains': 'Japanese Government (MEXT) Scholarship',
        'facts': {
            'provider': 'Japanese Government (MEXT)',
            'destination': 'Japan',
            'provider_type': 'GOVERNMENT',
        },
    },
    {
        'name': 'Commonwealth Master’s Scholarships',
        'organization': 'Commonwealth Scholarship Commission in the UK',
        'base_url': (
            'https://cscuk.fcdo.gov.uk/scholarships/'
            'commonwealth-masters-scholarships/'
        ),
        'source_type': 'GOVERNMENT',
        'record_mode': 'SCHOLARSHIP',
        'html_title_contains': 'Commonwealth Master',
        'html_closed_phrase': (
            'Applications for Commonwealth Master’s Scholarships for the '
            '2027/28 academic year are now closed'
        ),
        'application_link_contains': 'CSC Central',
        'application_link_hosts': ['portal.csccentralonline.org.uk'],
        'html_section_fields': {
            'eligibility': [
                'Applicant eligibility',
                'Eligible countries',
            ],
            'required_documents': ['Supporting documentation'],
            'benefits': ['Financial assistance'],
        },
        'eligibility_field': 'eligibility',
        'required_documents_field': 'required_documents',
        'benefits_field': 'benefits',
        'facts': {
            'provider': 'Commonwealth Scholarship Commission in the UK',
            'destination': 'United Kingdom',
            'degree_level': 'POSTGRADUATE',
            'scholarship_type': 'FULL',
            'program_type': 'GENERAL',
            'funding_type': 'FULLY_FUNDED',
            'provider_type': 'GOVERNMENT',
            'tuition_coverage_percent': 100,
            'travel_support': True,
            'application_fee': 0,
        },
    },
)


class Command(BaseCommand):
    help = (
        'Register reviewed official scholarship pages. Sources are inactive '
        'until explicitly activated after a successful collection check.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Write source registry entries; without this flag, only list them.',
        )
        parser.add_argument(
            '--activate',
            action='store_true',
            help='Activate the sources as well as registering them.',
        )

    def handle(self, *args, **options):
        if options['activate'] and not options['apply']:
            raise CommandError('Use --apply together with --activate.')

        normalized_urls = {
            normalize_url(definition['base_url'])
            for definition in OFFICIAL_SCHOLARSHIP_SOURCES
        }
        existing_sources = {
            normalize_url(source.base_url): source
            for source in OpportunitySource.objects.filter(
                base_url__in=normalized_urls
            )
        }
        if options['activate']:
            unverified = [
                definition['name']
                for definition in OFFICIAL_SCHOLARSHIP_SOURCES
                if (
                    normalize_url(definition['base_url']) not in existing_sources
                    or existing_sources[
                        normalize_url(definition['base_url'])
                    ].last_success_at is None
                    or existing_sources[
                        normalize_url(definition['base_url'])
                    ].reliability_status != 'HEALTHY'
                )
            ]
            if unverified:
                raise CommandError(
                    'Sources require a successful healthy collection before activation: '
                    + ', '.join(unverified)
                )

        for definition in OFFICIAL_SCHOLARSHIP_SOURCES:
            config = {
                'target': 'scholarship',
                'feed_url': definition['base_url'],
                'record_mode': definition.get('record_mode', 'SCHOLARSHIP'),
            }
            if definition.get('html_title_contains'):
                config['html_title_contains'] = definition['html_title_contains']
            for key in (
                'source_url_field',
                'id_field',
                'program_url_field',
                'programme_categories_field',
                'application_link_contains',
                'html_closed_phrase',
            ):
                if definition.get(key):
                    config[key] = definition[key]
            for key in (
                'application_link_hosts',
                'html_section_fields',
            ):
                if definition.get(key):
                    config[key] = definition[key]
            for key in (
                'eligibility_field',
                'required_documents_field',
                'benefits_field',
            ):
                if definition.get(key):
                    config[key] = definition[key]
            if definition.get('facts'):
                config['facts'] = definition['facts']
            if definition.get('html_closed_phrase'):
                config['html_closed_phrase'] = definition['html_closed_phrase']
            if definition.get('html_open_phrase'):
                config['html_open_phrase'] = definition['html_open_phrase']
            action = 'listed'
            if options['apply']:
                source_key = normalize_url(definition['base_url'])
                source = existing_sources.get(source_key)
                if source is None:
                    source = OpportunitySource.objects.create(
                        name=definition['name'],
                        organization=definition['organization'],
                        base_url=definition['base_url'],
                        source_type=definition['source_type'],
                        collection_method=definition.get(
                            'collection_method',
                            'PERMITTED_HTML',
                        ),
                        collection_config=config,
                        collection_interval_hours=168,
                        is_active=False,
                        reliability_status='UNKNOWN',
                    )
                    existing_sources[source_key] = source
                    action = f'created inactive; id={source.pk}'
                elif options['activate']:
                    source.is_active = True
                    source.reliability_status = 'HEALTHY'
                    source.save(update_fields=[
                        'is_active',
                        'reliability_status',
                        'updated_at',
                    ])
                    action = f'activated after healthy run; id={source.pk}'
                else:
                    action = (
                        f'existing; active={source.is_active}; id={source.pk}'
                    )
            self.stdout.write(f"{definition['name']}: {action}")
