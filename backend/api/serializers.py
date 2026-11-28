from rest_framework import serializers
from facilities.models import Facility
from data_management.models import FacilitySubmission, FacilityDataValue

class FacilitySerializer(serializers.ModelSerializer):
    county = serializers.CharField(source="sub_county.county.name", read_only=True)
    sub_county_name = serializers.CharField(source="sub_county.name", read_only=True)
    class Meta:
        model = Facility
        fields = ["id", "name", "code", "county", "sub_county_name", "level", "ownership", "is_active"]

class DataValueSerializer(serializers.ModelSerializer):
    indicator_code = serializers.CharField(source="indicator.code", read_only=True)
    indicator_name = serializers.CharField(source="indicator.name", read_only=True)
    class Meta:
        model = FacilityDataValue
        fields = ["id", "indicator_code", "indicator_name", "value", "notes"]

class SubmissionSerializer(serializers.ModelSerializer):
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    facility_code = serializers.CharField(source="facility.code", read_only=True)
    reporting_period = serializers.SerializerMethodField()

    def get_reporting_period(self, obj):
        return str(obj.period)
    values = DataValueSerializer(many=True, read_only=True)
    class Meta:
        model = FacilitySubmission
        fields = ["id", "facility_name", "facility_code", "reporting_period", "status", "submitted_at", "values"]
