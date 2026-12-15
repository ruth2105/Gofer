from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import (
    IsAssignedConsultant,
    IsAdminUser,
    IsConsultant,
    IsStudent,
    IsStudentOwner,
)
from apps.notifications.models import Notification
from apps.accounts.audit import record_security_event
from .models import Consultation
from .serializers import (
    AdminConsultationSerializer,
    ConsultantConsultationSerializer,
    ConsultantDirectorySerializer,
    ConsultantProfileSerializer,
    ConsultationCompletionSerializer,
    ConsultationConfirmationSerializer,
    ConsultationFeedbackSerializer,
    StudentConsultationSerializer,
)


class ConsultantProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ConsultantProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsConsultant]
    http_method_names = ['get', 'patch', 'head', 'options']

    def get_object(self):
        from apps.consultants.models import ConsultantProfile

        profile, _ = ConsultantProfile.objects.get_or_create(user=self.request.user)
        return profile


class PublicConsultantProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ConsultantProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'user_id'
    lookup_url_kwarg = 'pk'
    http_method_names = ['get', 'patch', 'head', 'options']

    def get_queryset(self):
        from apps.consultants.models import ConsultantProfile

        return ConsultantProfile.objects.filter(
            user__is_active=True,
            verification_status='VERIFIED',
        ).select_related('user')

    def get_object(self):
        from apps.consultants.models import ConsultantProfile
        from rest_framework.exceptions import PermissionDenied

        if self.request.method == 'PATCH':
            if str(self.request.user.id) != str(self.kwargs['pk']):
                raise PermissionDenied('You can only update your own consultant profile.')
            if self.request.user.role != 'CONSULTANT':
                raise PermissionDenied('Only consultants can update consultant profiles.')
            profile, _ = ConsultantProfile.objects.get_or_create(user=self.request.user)
            return profile
        return super().get_object()


class ConsultantDirectoryView(generics.ListAPIView):
    serializer_class = ConsultantDirectorySerializer
    permission_classes = [permissions.IsAuthenticated, IsStudent]
    pagination_class = None

    def get_queryset(self):
        from apps.consultants.models import ConsultantProfile

        return (
            ConsultantProfile.objects
            .filter(
                user__is_active=True,
                verification_status='VERIFIED',
                is_available=True,
            )
            .select_related('user')
        )


class StudentConsultationViewSet(viewsets.ModelViewSet):
    serializer_class = StudentConsultationSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        user = self.request.user

        # Students see their consultations
        if user.role == 'STUDENT':
            return (
                Consultation.objects
                .filter(student=user)
                .select_related('consultant', 'service')
            )

        # Consultants see consultations where they are the consultant
        elif user.role == 'CONSULTANT':
            return (
                Consultation.objects
                .filter(consultant=user)
                .select_related('student', 'service')
            )

        # Admins see all consultations
        elif user.is_staff or user.role in ['ADMIN', 'SUPERADMIN']:
            return Consultation.objects.all().select_related('student', 'consultant', 'service')

        # Others see nothing
        return Consultation.objects.none()

    def perform_create(self, serializer):
        # Only students can create consultations
        if self.request.user.role != 'STUDENT':
            raise ValidationError({'user': 'Only students can book consultations.'})

        with transaction.atomic():
            consultation = serializer.save(student=self.request.user)
            Notification.create_notification(
                user=consultation.consultant,
                type='CONSULTATION',
                title='New consultation request',
                message=f'{consultation.student.get_full_name() or consultation.student.email} requested "{consultation.title}".',
                action_url='/consultant/consultations',
                action_text='Review request',
                consultation=consultation,
            )

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def cancel(self, request, pk=None):
        consultation = self.get_object()

        # Only students can cancel consultations
        if request.user.role != 'STUDENT':
            raise ValidationError({'user': 'Only students can cancel consultations.'})

        if consultation.status not in ('PENDING', 'CONFIRMED'):
            raise ValidationError({'status': 'Only pending or confirmed consultations can be cancelled.'})
        if _consultation_start(consultation) <= timezone.now():
            raise ValidationError({'scheduled_time': 'A consultation cannot be cancelled after it has started.'})
        consultation.status = 'CANCELLED'
        consultation.save(update_fields=['status', 'updated_at'])
        Notification.create_notification(
            user=consultation.consultant,
            type='CONSULTATION',
            title='Consultation request cancelled',
            message=f'{consultation.student.get_full_name() or consultation.student.email} cancelled "{consultation.title}".',
            action_url='/consultant/consultations',
            action_text='View consultations',
            consultation=consultation,
        )
        return Response(self.get_serializer(consultation).data)

    @action(detail=True, methods=['post'])
    def feedback(self, request, pk=None):
        consultation = self.get_object()

        # Only students can submit feedback
        if request.user.role != 'STUDENT':
            raise ValidationError({'user': 'Only students can submit consultation feedback.'})

        if consultation.status != 'COMPLETED':
            raise ValidationError({'status': 'Feedback is available after a consultation is completed.'})
        if consultation.student_rating is not None:
            raise ValidationError({'rating': 'Feedback has already been submitted.'})
        serializer = ConsultationFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        consultation.student_rating = serializer.validated_data['rating']
        consultation.student_feedback = serializer.validated_data.get('feedback', '')
        consultation.save(update_fields=['student_rating', 'student_feedback', 'updated_at'])
        return Response(self.get_serializer(consultation).data)


class AdminConsultationViewSet(viewsets.ModelViewSet):
    serializer_class = AdminConsultationSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    queryset = Consultation.objects.select_related(
        'student',
        'consultant',
        'service',
    ).all()
    http_method_names = ('get', 'patch', 'put', 'head', 'options')
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = ('status', 'consultant', 'service')
    search_fields = (
        'student__first_name',
        'student__last_name',
        'student__email',
        'consultant__first_name',
        'consultant__last_name',
        'consultant__email',
        'title',
    )
    ordering_fields = ('scheduled_date', 'created_at', 'updated_at', 'status')
    ordering = ('-scheduled_date', '-scheduled_time')

    @transaction.atomic
    def perform_update(self, serializer):
        consultation = serializer.instance
        before = {
            'status': consultation.status,
            'consultant_id': str(consultation.consultant_id),
            'service_id': str(consultation.service_id) if consultation.service_id else None,
        }
        updated = serializer.save(
            completed_at=(
                timezone.now()
                if serializer.validated_data.get('status') == 'COMPLETED'
                and consultation.status != 'COMPLETED'
                else consultation.completed_at
            )
        )
        after = {
            'status': updated.status,
            'consultant_id': str(updated.consultant_id),
            'service_id': str(updated.service_id) if updated.service_id else None,
        }
        if before != after:
            record_security_event(
                'ADMIN_CONSULTATION_UPDATED',
                actor=self.request.user,
                details={
                    'object_type': 'consultation',
                    'object_id': str(updated.pk),
                    'before': before,
                    'after': after,
                },
            )

        if before['status'] != updated.status:
            Notification.create_notification(
                user=updated.student,
                type='CONSULTATION',
                title='Consultation status updated',
                message=f'Your consultation "{updated.title}" is now {updated.get_status_display().lower()}.',
                action_url='/student/consultations',
                action_text='View consultation',
                consultation=updated,
            )
        if before['consultant_id'] != str(updated.consultant_id):
            Notification.create_notification(
                user=updated.consultant,
                type='CONSULTATION',
                title='Consultation assigned',
                message=f'A consultation request "{updated.title}" has been assigned to you.',
                action_url='/consultant/consultations',
                action_text='View consultation',
                consultation=updated,
            )


class ConsultantAssignedConsultationsView(generics.ListAPIView):
    serializer_class = ConsultantConsultationSerializer
    permission_classes = [permissions.IsAuthenticated, IsConsultant]
    search_fields = ['student__first_name', 'student__last_name', 'student__email', 'title']
    ordering_fields = ['scheduled_date', 'scheduled_time', 'status', 'updated_at']
    ordering = ['scheduled_date', 'scheduled_time']

    def get_queryset(self):
        queryset = (
            Consultation.objects
            .filter(consultant=self.request.user)
            .select_related('student', 'service')
        )
        status_filter = self.request.query_params.get('status')
        if status_filter:
            valid_statuses = dict(Consultation.STATUS_CHOICES)
            if status_filter not in valid_statuses:
                raise ValidationError({'status': 'Choose a valid consultation status.'})
            queryset = queryset.filter(status=status_filter)
        return queryset


class ConsultantConsultationActionView(APIView):
    permission_classes = [
        permissions.IsAuthenticated,
        IsConsultant,
        IsAssignedConsultant,
    ]

    @transaction.atomic
    def post(self, request, consultation_id, action_name):
        consultation = get_object_or_404(
            Consultation.objects.filter(consultant=request.user).select_related('student', 'service'),
            id=consultation_id,
        )
        self.check_object_permissions(request, consultation)
        now = timezone.now()
        start = _consultation_start(consultation)
        if action_name == 'confirm':
            if consultation.status != 'PENDING':
                raise ValidationError({'status': 'Only pending consultations can be confirmed.'})
            if start <= now:
                raise ValidationError({'scheduled_time': 'Past consultation requests cannot be confirmed.'})
            serializer = ConsultationConfirmationSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            consultation.status = 'CONFIRMED'
            consultation.meeting_url = serializer.validated_data.get('meeting_url', '')
            consultation.save(update_fields=['status', 'meeting_url', 'updated_at'])
            Notification.create_notification(
                user=consultation.student,
                type='CONSULTATION',
                title='Consultation confirmed',
                message=f'Your consultation "{consultation.title}" has been confirmed.',
                action_url='/student/consultations',
                action_text='View consultation',
                consultation=consultation,
            )
        elif action_name == 'cancel':
            if consultation.status not in ('PENDING', 'CONFIRMED'):
                raise ValidationError({'status': 'Only pending or confirmed consultations can be cancelled.'})
            if start <= now:
                raise ValidationError({'scheduled_time': 'A consultation cannot be cancelled after it has started.'})
            consultation.status = 'CANCELLED'
            consultation.save(update_fields=['status', 'updated_at'])
            Notification.create_notification(
                user=consultation.student,
                type='CONSULTATION',
                title='Consultation cancelled',
                message=f'Your consultation "{consultation.title}" was cancelled by the consultant.',
                action_url='/student/consultations',
                action_text='View consultations',
                consultation=consultation,
            )
        elif action_name == 'complete':
            if consultation.status != 'CONFIRMED':
                raise ValidationError({'status': 'Only confirmed consultations can be completed.'})
            end = start + timedelta(minutes=consultation.duration_minutes)
            if end > now:
                raise ValidationError({'scheduled_time': 'A consultation can be completed after its scheduled end time.'})
            serializer = ConsultationCompletionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            consultation.status = 'COMPLETED'
            consultation.completed_at = now
            consultation.consultant_notes = serializer.validated_data.get('consultant_notes', '')
            consultation.action_items = serializer.validated_data.get('action_items', [])
            consultation.save(update_fields=[
                'status',
                'completed_at',
                'consultant_notes',
                'action_items',
                'updated_at',
            ])
            Notification.create_notification(
                user=consultation.student,
                type='CONSULTATION',
                title='Consultation completed',
                message=f'Your consultation "{consultation.title}" has been marked complete.',
                action_url='/student/consultations',
                action_text='Rate session',
                consultation=consultation,
            )
        else:
            raise ValidationError({'action': 'Choose confirm, cancel, or complete.'})

        return Response(ConsultantConsultationSerializer(consultation).data, status=status.HTTP_200_OK)


def _consultation_start(consultation):
    try:
        return datetime.combine(
            consultation.scheduled_date,
            consultation.scheduled_time,
            tzinfo=ZoneInfo(consultation.timezone),
        )
    except (TypeError, ValueError, ZoneInfoNotFoundError) as error:
        raise ValidationError({
            'timezone': 'This consultation has invalid time-zone data; contact support.',
        }) from error
