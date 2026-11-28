from rest_framework.routers import DefaultRouter
from .views import FacilityViewSet, SubmissionViewSet, DataValueViewSet
router = DefaultRouter()
router.register("facilities", FacilityViewSet, basename="api-facility")
router.register("submissions", SubmissionViewSet, basename="api-submission")
router.register("data-values", DataValueViewSet, basename="api-data-value")
urlpatterns = router.urls
