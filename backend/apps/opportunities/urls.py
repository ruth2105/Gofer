from rest_framework.routers import DefaultRouter

from .views import (
    AdminCollectionRunViewSet,
    AdminOpportunitySourceRecordViewSet,
    AdminOpportunitySourceViewSet,
    AdminTelegramSubmissionViewSet,
    OpportunityViewSet,
)

app_name = 'opportunities'

router = DefaultRouter()
router.register(
    'admin/sources',
    AdminOpportunitySourceViewSet,
    basename='admin-source',
)
router.register(
    'admin/source-records',
    AdminOpportunitySourceRecordViewSet,
    basename='admin-source-record',
)
router.register(
    'admin/collection-runs',
    AdminCollectionRunViewSet,
    basename='admin-collection-run',
)
router.register(
    'admin/telegram-submissions',
    AdminTelegramSubmissionViewSet,
    basename='admin-telegram-submission',
)
router.register('', OpportunityViewSet, basename='opportunity')

urlpatterns = router.urls
