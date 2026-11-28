from django import forms


class RejectionForm(forms.Form):
    review_notes = forms.CharField(
        label="Reason for rejection",
        min_length=10,
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Explain what must be corrected before resubmission."}),
        help_text="Provide actionable feedback. The submitter will see this reason in the submission history.",
    )
