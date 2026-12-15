"""
Public read-only API for active services.
"""

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, permissions, viewsets

from apps.accounts.audit import record_security_event
from apps.common.permissions import IsAdminUser
from .models import Service
from .serializers import AdminServiceSerializer, ServiceSerializer


class ServiceViewSet(viewsets.ReadOnlyModelViewSet):
    """List and retrieve active services without exposing provider accounts."""

    queryset = Service.objects.filter(is_active=True)
    serializer_class = ServiceSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ['category', 'is_featured']
    search_fields = ['title', 'short_description', 'description']
    ordering_fields = ['title', 'price', 'created_at']
    ordering = ['-is_featured', 'category', 'title']
    lookup_field = 'slug'

    @extend_schema(
        tags=['Services'],
        summary='List active services',
        description='Get the public catalogue of active services.',
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(
        tags=['Services'],
        summary='Get service details',
        description='Retrieve an active service by its slug.',
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)


class AdminServiceViewSet(viewsets.ModelViewSet):
    serializer_class = AdminServiceSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    queryset = Service.objects.select_related('consultant').all()
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = ('category', 'is_active', 'is_featured', 'consultant')
    search_fields = ('title', 'short_description', 'description')
    ordering_fields = ('title', 'price', 'created_at', 'updated_at')
    ordering = ('-is_featured', 'category', 'title')
    http_method_names = ('get', 'post', 'patch', 'put', 'head', 'options')

    def perform_create(self, serializer):
        service = serializer.save()
        record_security_event(
            'ADMIN_SERVICE_CREATED',
            actor=self.request.user,
            details={
                'object_type': 'service',
                'object_id': str(service.pk),
                'title': service.title,
            },
        )

    def perform_update(self, serializer):
        service = serializer.save()
        record_security_event(
            'ADMIN_SERVICE_UPDATED',
            actor=self.request.user,
            details={
                'object_type': 'service',
                'object_id': str(service.pk),
                'title': service.title,
                'changed_fields': sorted(serializer.validated_data.keys()),
            },
        )
