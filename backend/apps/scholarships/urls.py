"""
URL patterns for scholarships.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AdminScholarshipViewSet,
    EligibleScholarshipsView,
    LocalScholarshipSourcePreviewView,
    ScholarshipViewSet,
)

app_name = 'scholarships'

router = DefaultRouter()
router.register(r'admin', AdminScholarshipViewSet, basename='admin-scholarship')
router.register(r'', ScholarshipViewSet, basename='scholarship')

urlpatterns = [
    path(
        'preview-records/',
        LocalScholarshipSourcePreviewView.as_view(),
        name='local-source-preview',
    ),
    path(
        'eligible-for-me/',
        EligibleScholarshipsView.as_view(),
        name='eligible-for-me',
    ),
    path('', include(router.urls)),
]
