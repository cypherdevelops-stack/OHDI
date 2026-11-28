from django import forms
from facilities.access import facilities_for_user
from .models import ReportingPeriod

class SubmissionUploadForm(forms.Form):
    facility = forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={"class": "form-control"}))
    reporting_month = forms.CharField(widget=forms.TextInput(attrs={"type": "month", "class": "form-control"}))
    data_file = forms.FileField(widget=forms.ClearableFileInput(attrs={"class": "form-control", "accept": ".csv,.xlsx"}))
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}))

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["facility"].queryset = facilities_for_user(user) if user else facilities_for_user_queryset_none()
        if user and user.facility_id and user.role in {"FACILITY_ADMIN", "DATA_OFFICER", "READ_ONLY"}:
            self.fields["facility"].initial = user.facility_id
            self.fields["facility"].disabled = True


def facilities_for_user_queryset_none():
    from facilities.models import Facility
    return Facility.objects.none()
