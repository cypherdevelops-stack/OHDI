from django.urls import path
from . import views
app_name = "reports"
urlpatterns = [path("", views.report_home, name="home"), path("summary.csv", views.summary_csv, name="csv"), path("summary.pdf", views.summary_pdf, name="pdf")]
