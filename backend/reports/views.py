import csv
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from facilities.access import facilities_for_user
from data_management.models import FacilitySubmission, FacilityDataValue
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

@login_required
def report_home(request):
    return render(request, "reports/home.html")

@login_required
def summary_csv(request):
    facilities = facilities_for_user(request.user)
    submissions = FacilitySubmission.objects.filter(facility__in=facilities).select_related("facility", "period").order_by("facility__name", "period__year", "period__month")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="ohdi_facility_submission_summary.csv"'
    writer = csv.writer(response)
    writer.writerow(["facility_code", "facility_name", "sub_county", "county", "year", "month", "status", "quality_score"])
    for item in submissions:
        score = getattr(getattr(item, "quality_assessment", None), "overall_score", "")
        writer.writerow([item.facility.code, item.facility.name, item.facility.sub_county.name, item.facility.sub_county.county.name, item.period.year, item.period.month, item.status, score if score is not None else ""])
    return response

@login_required
def summary_pdf(request):
    facilities = facilities_for_user(request.user)
    submissions = FacilitySubmission.objects.filter(facility__in=facilities).select_related("facility", "period").order_by("-submitted_at")[:100]
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="ohdi_summary_report.pdf"'
    pdf = canvas.Canvas(response, pagesize=landscape(A4))
    width, height = landscape(A4)
    pdf.setTitle("OHDI Facility Submission Summary")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(40, height - 45, "OpenHealth Data Intelligence")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(40, height - 63, f"Facility submission summary | Scope: {request.user.get_full_name() or request.user.username}")
    pdf.drawString(40, height - 78, "Synthetic / user-submitted aggregate data. Interpret scores using the documented quality methodology.")
    y = height - 112
    headers = ["Facility", "Code", "Period", "Status", "Quality"]
    x_positions = [40, 280, 360, 455, 555]
    pdf.setFont("Helvetica-Bold", 9)
    for x, label in zip(x_positions, headers): pdf.drawString(x, y, label)
    y -= 8
    pdf.line(40, y, width - 40, y)
    y -= 18
    pdf.setFont("Helvetica", 9)
    for item in submissions:
        if y < 45:
            pdf.showPage(); y = height - 50; pdf.setFont("Helvetica", 9)
        score = getattr(getattr(item, "quality_assessment", None), "overall_score", None)
        row = [item.facility.name[:32], item.facility.code, str(item.period), item.status, f"{score}%" if score is not None else "N/A"]
        for x, value in zip(x_positions, row): pdf.drawString(x, y, str(value))
        y -= 16
    pdf.save()
    return response
