from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from facilities.access import facilities_for_user
from facilities.models import Facility
from data_management.models import FacilitySubmission, FacilityDataValue
from .serializers import FacilitySerializer, SubmissionSerializer, DataValueSerializer, AnomalyAlertSerializer
from quality.models import AnomalyAlert
from quality.anomaly_detector import transition_anomaly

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


class AnomalyAlertViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AnomalyAlertSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = AnomalyAlert.objects.filter(facility__in=facilities_for_user(self.request.user)).select_related("facility__sub_county__county", "reporting_period", "submission", "indicator", "reviewed_by")
        params = self.request.query_params
        if params.get("county"):
            qs = qs.filter(facility__sub_county__county__code=params["county"])
        if params.get("severity"):
            qs = qs.filter(severity=params["severity"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("reporting_period"):
            year, month = params["reporting_period"].split("-")
            qs = qs.filter(reporting_period__year=year, reporting_period__month=month)
        return qs

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        alert = self.get_object()
        status = request.data.get("status")
        notes = request.data.get("reviewer_notes", "")
        if status not in {value for value, _ in AnomalyAlert.Status.choices}:
            return Response({"detail": "Unsupported anomaly status."}, status=400)
        if not notes.strip():
            return Response({"detail": "reviewer_notes is required."}, status=400)
        try:
            transition_anomaly(alert, user=request.user, status=status, notes=notes)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(self.get_serializer(alert).data)
