from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminConsultationViewSet,
    ConsultantAssignedConsultationsView,
    ConsultantConsultationActionView,
    ConsultantDirectoryView,
    ConsultantProfileView,
    PublicConsultantProfileView,
    StudentConsultationViewSet,
)

app_name = 'consultations'

router = DefaultRouter()
router.register(r'', StudentConsultationViewSet, basename='consultation')

urlpatterns = [
    path(
        'admin/',
        AdminConsultationViewSet.as_view({'get': 'list'}),
        name='admin-consultation-list',
    ),
    path(
        'admin/<uuid:pk>/',
        AdminConsultationViewSet.as_view({
            'get': 'retrieve',
            'patch': 'partial_update',
            'put': 'update',
        }),
        name='admin-consultation-detail',
    ),
    path('me/', ConsultantProfileView.as_view(), name='consultant-profile'),
    path('<uuid:pk>/', PublicConsultantProfileView.as_view(), name='consultant-profile'),
    path('consultants/', ConsultantDirectoryView.as_view(), name='consultant-directory'),
    path('consultant/assigned/', ConsultantAssignedConsultationsView.as_view(), name='consultant-assigned'),
    path(
        'consultant/assigned/<uuid:consultation_id>/<str:action_name>/',
        ConsultantConsultationActionView.as_view(),
        name='consultant-consultation-action',
    ),
    path('', include(router.urls)),
]
