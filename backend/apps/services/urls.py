"""
URL patterns for the public service catalogue.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AdminServiceViewSet, ServiceViewSet

app_name = 'services'

router = DefaultRouter()
router.register(r'admin', AdminServiceViewSet, basename='admin-service')
router.register(r'', ServiceViewSet, basename='service')

urlpatterns = [
    path('', include(router.urls)),
]
