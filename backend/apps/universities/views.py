"""
Views for University model.
"""

from rest_framework import viewsets, filters, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, OpenApiParameter

from apps.accounts.audit import record_security_event
from apps.common.permissions import IsAdminUser
from .models import University
from .serializers import (
    AdminUniversitySerializer,
    UniversityDetailSerializer,
    UniversityListSerializer,
)


class UniversityViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for listing and retrieving universities.
    
    Filtering options:
    - country: Filter by country
    - city: Filter by city
    - type: Filter by university type
    - is_featured: Filter featured universities
    - is_partner: Filter partner universities
    - search: Search in name, city, country
    """
    
    queryset = University.objects.filter(is_active=True)
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['country', 'city', 'type', 'is_featured', 'is_partner']
    search_fields = ['name', 'city', 'country', 'description']
    ordering_fields = ['world_ranking', 'national_ranking', 'created_at', 'view_count']
    ordering = ['world_ranking', 'name']
    lookup_field = 'slug'
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return UniversityDetailSerializer
        return UniversityListSerializer
    
    @extend_schema(
        tags=['Universities'],
        summary='Get university details',
        description='Retrieve detailed information about a specific university.',
    )
    def retrieve(self, request, *args, **kwargs):
        """Increment view count when university is viewed."""
        instance = self.get_object()
        instance.increment_view_count()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
    
    @extend_schema(
        tags=['Universities'],
        summary='List universities',
        description='Get list of universities with filtering and search capabilities.',
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class AdminUniversityViewSet(viewsets.ModelViewSet):
    """Protected university catalogue management with soft archiving."""

    queryset = University.objects.all()
    serializer_class = AdminUniversitySerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ('country', 'city', 'type', 'is_featured', 'is_partner', 'is_active')
    search_fields = ('name', 'city', 'country', 'description')
    ordering_fields = ('world_ranking', 'national_ranking', 'created_at', 'view_count')
    ordering = ('world_ranking', 'name')
    lookup_field = 'slug'
    http_method_names = ('get', 'post', 'patch', 'put', 'head', 'options')

    def perform_create(self, serializer):
        university = serializer.save()
        record_security_event(
            'ADMIN_UNIVERSITY_CREATED',
            actor=self.request.user,
            details={
                'object_type': 'university',
                'object_id': str(university.pk),
                'name': university.name,
            },
        )

    def perform_update(self, serializer):
        university = serializer.save()
        record_security_event(
            'ADMIN_UNIVERSITY_UPDATED',
            actor=self.request.user,
            details={
                'object_type': 'university',
                'object_id': str(university.pk),
                'name': university.name,
                'changed_fields': sorted(serializer.validated_data.keys()),
            },
        )

    @action(detail=True, methods=('post',))
    def archive(self, request, slug=None):
        university = self.get_object()
        university.is_active = False
        university.save(update_fields=('is_active', 'updated_at'))
        record_security_event(
            'ADMIN_UNIVERSITY_ARCHIVED',
            actor=request.user,
            details={
                'object_type': 'university',
                'object_id': str(university.pk),
                'name': university.name,
            },
        )
        return Response(self.get_serializer(university).data)

    @action(detail=True, methods=('post',))
    def restore(self, request, slug=None):
        university = self.get_object()
        university.is_active = True
        university.save(update_fields=('is_active', 'updated_at'))
        record_security_event(
            'ADMIN_UNIVERSITY_RESTORED',
            actor=request.user,
            details={
                'object_type': 'university',
                'object_id': str(university.pk),
                'name': university.name,
            },
        )
        return Response(self.get_serializer(university).data)
