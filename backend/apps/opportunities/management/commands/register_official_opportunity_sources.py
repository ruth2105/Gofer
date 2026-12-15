from django.core.management.base import BaseCommand, CommandError

from apps.opportunities.models import OpportunitySource, normalize_url


OFFICIAL_OPPORTUNITY_SOURCES = (
    {
        'name': 'EURAXESS Research Job Listings',
        'organization': 'European Commission EURAXESS',
        'base_url': 'https://euraxess.ec.europa.eu/jobs/search',
        'source_type': 'GOVERNMENT',
        'collection_method': 'PERMITTED_HTML',
        'collection_config': {
            'target': 'opportunity',
            'adapter': 'euraxess_jobs',
            'category': 'JOB',
            'max_records': 10,
        },
    },
    {
        'name': 'U.S. National Science Foundation Funding Opportunities',
        'organization': 'U.S. National Science Foundation',
        'base_url': 'https://www.nsf.gov/rss/rss_www_funding.xml',
        'source_type': 'GOVERNMENT',
        'collection_method': 'RSS',
        'collection_config': {
            'target': 'opportunity',
            'category': 'GRANT',
        },
    },
)


class Command(BaseCommand):
    help = (
        'Register official non-scholarship feeds as inactive sources. '
        'Activate them only after a successful test collection.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Create missing source registry entries; otherwise list them.',
        )
        parser.add_argument(
            '--activate',
            action='store_true',
            help='Activate registered sources only after a healthy collection run.',
        )

    def handle(self, *args, **options):
        if options['activate'] and not options['apply']:
            raise CommandError('Use --apply together with --activate.')
        normalized_urls = {
            normalize_url(definition['base_url'])
            for definition in OFFICIAL_OPPORTUNITY_SOURCES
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
                for definition in OFFICIAL_OPPORTUNITY_SOURCES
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

        for definition in OFFICIAL_OPPORTUNITY_SOURCES:
            action = 'listed'
            if options['apply']:
                source = existing_sources.get(
                    normalize_url(definition['base_url'])
                )
                if source is None:
                    source = OpportunitySource.objects.create(
                        name=definition['name'],
                        organization=definition['organization'],
                        base_url=definition['base_url'],
                        source_type=definition['source_type'],
                        collection_method=definition['collection_method'],
                        collection_config=definition['collection_config'],
                        collection_interval_hours=6,
                        is_active=False,
                        reliability_status='UNKNOWN',
                    )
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
                    action = f'existing; active={source.is_active}; id={source.pk}'
            self.stdout.write(f"{definition['name']}: {action}")
