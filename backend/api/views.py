from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from facilities.access import facilities_for_user
from facilities.models import Facility
from data_management.models import FacilitySubmission, FacilityDataValue
from .serializers import FacilitySerializer, SubmissionSerializer, DataValueSerializer

class ScopedReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]

class FacilityViewSet(ScopedReadOnlyViewSet):
    serializer_class = FacilitySerializer
    def get_queryset(self): return facilities_for_user(self.request.user)

class SubmissionViewSet(ScopedReadOnlyViewSet):
    serializer_class = SubmissionSerializer
    def get_queryset(self): return FacilitySubmission.objects.filter(facility__in=facilities_for_user(self.request.user)).select_related("facility", "period").prefetch_related("values__indicator")

class DataValueViewSet(ScopedReadOnlyViewSet):
    serializer_class = DataValueSerializer
    def get_queryset(self): return FacilityDataValue.objects.filter(submission__facility__in=facilities_for_user(self.request.user)).select_related("indicator", "submission")
