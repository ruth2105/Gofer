import csv

from django.http import HttpResponse
from django.utils import timezone
from django.db.models import Count, Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.db import transaction

from apps.accounts.models import User
from apps.common.permissions import (
    IsAdminUser,
    IsAssignedConsultant,
    IsConsultant,
    IsStudent,
    IsStudentOwner,
)
from apps.consultations.models import Consultation
from apps.destinations.models import Destination
from apps.notifications.models import Notification
from apps.opportunities.models import (
    CollectionRun,
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
)
from apps.opportunities.querysets import public_opportunities
from apps.scholarships.models import Scholarship
from apps.services.models import Service
from apps.universities.models import University
from .models import Application, SavedOpportunity
from .serializers import (
    AdminApplicationSerializer,
    ApplicationSerializer,
    ConsultantApplicationSerializer,
    SavedOpportunitySerializer,
)


class AdminOverviewView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def get(self, request):
        report = build_admin_report()
        return Response({
            'users': {
                'students': report['users']['students'],
                'consultants': report['users']['consultants'],
                'administrators': report['users']['administrators'],
            },
            'catalogues': report['catalogues'],
            'opportunities': {
                'published': report['opportunities']['published'],
                'pending_review': report['opportunities']['pending_review'],
                'active_sources': report['opportunities']['active_sources'],
            },
            'applications': report['applications'],
            'consultations': report['consultations'],
        })


def build_admin_report():
    application_status_counts = Application.objects.values('status').annotate(
        count=Count('id')
    )
    consultation_status_counts = Consultation.objects.values('status').annotate(
        count=Count('id')
    )
    saved_status_counts = SavedOpportunity.objects.values('status').annotate(
        count=Count('id')
    )
    collection_status_counts = dict(
        CollectionRun.objects.values('status')
        .annotate(count=Count('id'))
        .values_list('status', 'count')
    )
    collection_total = sum(collection_status_counts.values())
    completed_runs = sum(
        collection_status_counts.get(run_status, 0)
        for run_status in ('SUCCEEDED', 'PARTIAL', 'FAILED')
    )
    succeeded_runs = collection_status_counts.get('SUCCEEDED', 0)
    collection_success_rate = round(
        succeeded_runs / completed_runs * 100,
        1,
    ) if completed_runs else 0
    categories = list(
        Opportunity.objects.values('category')
        .annotate(count=Count('id'))
        .order_by('category')
    )
    sources = list(
        OpportunitySource.objects.annotate(
            record_count=Count('source_records', distinct=True),
            verified_record_count=Count(
                'source_records',
                filter=Q(source_records__verification_status='VERIFIED'),
                distinct=True,
            ),
            run_count=Count('collection_runs', distinct=True),
        )
        .order_by('name')
        .values(
            'id',
            'name',
            'is_active',
            'reliability_status',
            'record_count',
            'verified_record_count',
            'run_count',
            'last_success_at',
            'last_failure_at',
        )
    )

    return {
        'as_of': timezone.now().isoformat(),
        'users': {
            'registered': User.objects.count(),
            'students': User.objects.filter(role='STUDENT').count(),
            'consultants': User.objects.filter(role='CONSULTANT').count(),
            'administrators': User.objects.filter(role__in=['ADMIN', 'SUPERADMIN']).count(),
            'active_students': User.objects.filter(role='STUDENT', is_active=True).count(),
            'active_consultants': User.objects.filter(role='CONSULTANT', is_active=True).count(),
            'verified_students': User.objects.filter(role='STUDENT', is_verified=True).count(),
        },
        'catalogues': {
            'published_scholarships': Scholarship.objects.filter(is_published=True).count(),
            'universities': University.objects.count(),
            'destinations': Destination.objects.count(),
            'active_services': Service.objects.filter(is_active=True).count(),
        },
        'opportunities': {
            'total': Opportunity.objects.count(),
            'published': public_opportunities().count(),
            'pending_review': OpportunitySourceRecord.objects.filter(
                opportunity__isnull=False,
                verification_status__in=('DISCOVERED', 'NEEDS_REVIEW'),
            ).values('opportunity_id').distinct().count(),
            'active_sources': OpportunitySource.objects.filter(is_active=True).count(),
            'categories': categories,
            'sources': sources,
        },
        'applications': {
            'total': Application.objects.count(),
            'by_status': {
                item['status']: item['count']
                for item in application_status_counts
            },
        },
        'saved_opportunities': {
            'total': SavedOpportunity.objects.count(),
            'by_status': {
                item['status']: item['count']
                for item in saved_status_counts
            },
        },
        'consultations': {
            'total': Consultation.objects.count(),
            'by_status': {
                item['status']: item['count']
                for item in consultation_status_counts
            },
        },
        'collections': {
            'total': collection_total,
            'by_status': collection_status_counts,
            'success_rate': collection_success_rate,
            'failed': collection_status_counts.get('FAILED', 0),
            'partial': collection_status_counts.get('PARTIAL', 0),
        },
    }


class AdminReportView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def get(self, request):
        return Response(build_admin_report())


class AdminReportCsvView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]

    def get(self, request):
        report = build_admin_report()
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="gofer-admin-report.csv"'
        writer = csv.writer(response)
        writer.writerow(('report_group', 'label', 'value', 'as_of'))
        as_of = report['as_of']

        def write_value(group, label, value):
            writer.writerow(
                (_safe_csv_cell(group), _safe_csv_cell(label), _safe_csv_cell(value), as_of)
            )

        for group in (
            'users',
            'catalogues',
            'opportunities',
            'applications',
            'saved_opportunities',
            'consultations',
            'collections',
        ):
            section = report[group]
            for key, value in section.items():
                if isinstance(value, dict):
                    for nested_key, nested_value in value.items():
                        if isinstance(nested_value, (str, int, float)):
                            write_value(group, f'{key}.{nested_key}', nested_value)
                elif isinstance(value, (str, int, float)):
                    write_value(group, key, value)

        for row in report['opportunities']['categories']:
            write_value('opportunity_categories', row['category'], row['count'])
        for row in report['opportunities']['sources']:
            write_value(
                'opportunity_sources',
                row['name'],
                f"records={row['record_count']}; verified={row['verified_record_count']}; runs={row['run_count']}",
            )
        return response


class AdminApplicationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = AdminApplicationSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    http_method_names = ['get', 'patch', 'head', 'options']
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = ('status', 'application_type', 'consultant')
    search_fields = (
        'student__first_name',
        'student__last_name',
        'student__email',
        'university__name',
        'scholarship__name',
        'program_name',
    )
    ordering_fields = ('created_at', 'updated_at', 'deadline_date', 'status')
    ordering = ('-updated_at',)

    def get_queryset(self):
        return Application.objects.select_related(
            'student',
            'consultant',
            'university',
            'scholarship',
        ).all()

    @transaction.atomic
    def perform_update(self, serializer):
        application = Application.objects.select_for_update().get(
            pk=serializer.instance.pk,
        )
        serializer.instance = application
        before = {
            'status': application.status,
            'consultant_id': str(application.consultant_id) if application.consultant_id else None,
            'admin_notes': application.admin_notes,
        }
        updated = serializer.save()
        status_changed = before['status'] != updated.status
        consultant_changed = before['consultant_id'] != (
            str(updated.consultant_id) if updated.consultant_id else None
        )

        if status_changed:
            updates = updated.status_updates
            if not isinstance(updates, list):
                raise ValidationError({'status_updates': 'Application history is invalid.'})
            updates.append({
                'status': updated.status,
                'note': 'Status updated by an administrator.',
                'timestamp': timezone.now().isoformat(),
            })
            updated.status_updates = updates
            updated.decision_date = (
                timezone.localdate()
                if updated.status in ('ACCEPTED', 'REJECTED', 'WAITLISTED')
                else None
            )
            updated.save(update_fields=('status_updates', 'decision_date', 'updated_at'))
            Notification.create_notification(
                user=updated.student,
                type='APPLICATION',
                title='Application status updated',
                message=(
                    f'Your application status is now '
                    f'{updated.get_status_display().lower()}.'
                ),
                action_url='/student/applications',
                action_text='View application',
                application=updated,
            )

        if consultant_changed and updated.consultant_id:
            Notification.create_notification(
                user=updated.consultant,
                type='APPLICATION',
                title='Application assigned',
                message='A student application has been assigned to you for review.',
                action_url='/consultant',
                action_text='View assigned applications',
                application=updated,
            )

        after = {
            'status': updated.status,
            'consultant_id': str(updated.consultant_id) if updated.consultant_id else None,
            'admin_notes_changed': before['admin_notes'] != updated.admin_notes,
        }
        if (
            before['status'] != after['status']
            or before['consultant_id'] != after['consultant_id']
            or after['admin_notes_changed']
        ):
            from apps.accounts.audit import record_security_event

            record_security_event(
                'ADMIN_APPLICATION_UPDATED',
                actor=self.request.user,
                target=updated.student,
                details={
                    'object_type': 'application',
                    'object_id': str(updated.pk),
                    'before': {
                        'status': before['status'],
                        'consultant_id': before['consultant_id'],
                    },
                    'after': after,
                },
            )


def _safe_csv_cell(value):
    cell = str(value)
    if cell.startswith(('=', '+', '-', '@', '\t', '\r')):
        return f"'{cell}"
    return cell


class ConsultantAssignedApplicationsView(ListAPIView):
    serializer_class = ConsultantApplicationSerializer
    permission_classes = [permissions.IsAuthenticated, IsConsultant]
    search_fields = ['student__first_name', 'student__last_name', 'student__email']
    ordering_fields = ['updated_at', 'deadline_date', 'status']
    ordering = ['-updated_at']

    def get_queryset(self):
        queryset = (
            Application.objects
            .filter(consultant=self.request.user)
            .select_related('student', 'university', 'scholarship')
        )
        status_filter = self.request.query_params.get('status')
        valid_statuses = dict(Application.STATUS_CHOICES)
        if status_filter:
            if status_filter not in valid_statuses:
                raise ValidationError({'status': 'Choose a valid application status.'})
            queryset = queryset.filter(status=status_filter)
        return queryset


class ConsultantStartApplicationReviewView(APIView):
    permission_classes = [
        permissions.IsAuthenticated,
        IsConsultant,
        IsAssignedConsultant,
    ]

    def post(self, request, application_id):
        note = request.data.get('note', '')
        if not isinstance(note, str) or len(note) > 500:
            raise ValidationError({'note': 'Enter a review note of up to 500 characters.'})
        note = note.strip()

        with transaction.atomic():
            application = get_object_or_404(
                Application.objects.select_for_update(),
                id=application_id,
                consultant=request.user,
            )
            self.check_object_permissions(request, application)
            if application.status != 'SUBMITTED':
                raise ValidationError({
                    'status': 'Only submitted applications can be moved into review.'
                })

            application.add_status_update(
                'UNDER_REVIEW',
                note or 'A consultant has started reviewing this application.',
            )
            Notification.create_notification(
                user=application.student,
                type='APPLICATION',
                title='Application review started',
                message='A consultant has started reviewing your application.',
                action_url='/student/applications',
                action_text='View application',
                application=application,
            )

        return Response(ConsultantApplicationSerializer(application).data)


class ApplicationViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ApplicationSerializer
    permission_classes = [
        permissions.IsAuthenticated,
        IsStudent,
        IsStudentOwner,
    ]
    http_method_names = ['get', 'post', 'put', 'patch', 'head', 'options']

    def get_queryset(self):
        return (
            Application.objects
            .filter(student=self.request.user)
            .select_related('university', 'scholarship')
        )

    def perform_create(self, serializer):
        serializer.save(student=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.status != 'DRAFT':
            raise PermissionDenied('Only draft applications can be edited.')
        serializer.save()

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        application = self.get_object()
        if application.status != 'DRAFT':
            raise ValidationError({'status': 'Only draft applications can be marked as submitted.'})

        application.submission_date = timezone.now()
        application.add_status_update('SUBMITTED', 'Marked as submitted by the student.')
        return Response(self.get_serializer(application).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def withdraw(self, request, pk=None):
        application = self.get_object()
        if application.status != 'SUBMITTED':
            raise ValidationError({'status': 'Only submitted applications can be withdrawn.'})

        application.add_status_update('WITHDRAWN', 'Withdrawn by the student.')
        return Response(self.get_serializer(application).data, status=status.HTTP_200_OK)


class SavedOpportunityViewSet(viewsets.ModelViewSet):
    serializer_class = SavedOpportunitySerializer
    permission_classes = [permissions.IsAuthenticated, IsStudent]
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return (
            SavedOpportunity.objects
            .filter(student=self.request.user)
            .select_related('opportunity')
            .prefetch_related('opportunity__source_records__source')
        )

    def perform_create(self, serializer):
        serializer.save(student=self.request.user)
