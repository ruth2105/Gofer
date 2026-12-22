"""
Views for Destination model.
"""

from rest_framework import viewsets, filters, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema

from apps.accounts.audit import record_security_event
from apps.common.permissions import IsAdminUser
from .models import Destination
from .serializers import (
    AdminDestinationSerializer,
    DestinationDetailSerializer,
    DestinationListSerializer,
)


class DestinationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for listing and retrieving study destinations.
    """
    
    queryset = Destination.objects.filter(is_active=True)
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['is_popular', 'is_featured', 'english_required', 'work_while_studying']
    search_fields = ['name', 'description', 'primary_language']
    ordering_fields = ['popularity_rank', 'average_tuition_fee', 'view_count']
    ordering = ['popularity_rank', 'name']
    lookup_field = 'slug'
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return DestinationDetailSerializer
        return DestinationListSerializer
    
    @extend_schema(
        tags=['Destinations'],
        summary='Get destination details',
        description='Retrieve detailed information about a study destination.',
    )
    def retrieve(self, request, *args, **kwargs):
        """Increment view count when destination is viewed."""
        instance = self.get_object()
        instance.increment_view_count()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
    
    @extend_schema(
        tags=['Destinations'],
        summary='List study destinations',
        description='Get list of study abroad destinations.',
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class AdminDestinationViewSet(viewsets.ModelViewSet):
    """Protected destination catalogue management with soft archiving."""

    queryset = Destination.objects.all()
    serializer_class = AdminDestinationSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ('is_popular', 'is_featured', 'english_required', 'work_while_studying', 'is_active')
    search_fields = ('name', 'description', 'primary_language')
    ordering_fields = ('popularity_rank', 'average_tuition_fee', 'view_count')
    ordering = ('popularity_rank', 'name')
    lookup_field = 'slug'
    http_method_names = ('get', 'post', 'patch', 'put', 'head', 'options')

    def perform_create(self, serializer):
        destination = serializer.save()
        record_security_event(
            'ADMIN_DESTINATION_CREATED',
            actor=self.request.user,
            details={
                'object_type': 'destination',
                'object_id': str(destination.pk),
                'name': destination.name,
            },
        )

    def perform_update(self, serializer):
        destination = serializer.save()
        record_security_event(
            'ADMIN_DESTINATION_UPDATED',
            actor=self.request.user,
            details={
                'object_type': 'destination',
                'object_id': str(destination.pk),
                'name': destination.name,
                'changed_fields': sorted(serializer.validated_data.keys()),
            },
        )

    @action(detail=True, methods=('post',))
    def archive(self, request, slug=None):
        destination = self.get_object()
        destination.is_active = False
        destination.save(update_fields=('is_active', 'updated_at'))
        record_security_event(
            'ADMIN_DESTINATION_ARCHIVED',
            actor=request.user,
            details={
                'object_type': 'destination',
                'object_id': str(destination.pk),
                'name': destination.name,
            },
        )
        return Response(self.get_serializer(destination).data)

    @action(detail=True, methods=('post',))
    def restore(self, request, slug=None):
        destination = self.get_object()
        destination.is_active = True
        destination.save(update_fields=('is_active', 'updated_at'))
        record_security_event(
            'ADMIN_DESTINATION_RESTORED',
            actor=request.user,
            details={
                'object_type': 'destination',
                'object_id': str(destination.pk),
                'name': destination.name,
            },
        )
        return Response(self.get_serializer(destination).data)
