from django.urls import path

from . import anomaly_views

app_name = "anomalies"
urlpatterns = [
    path("", anomaly_views.anomaly_list, name="list"),
    path("<int:pk>/", anomaly_views.anomaly_detail, name="detail"),
]
