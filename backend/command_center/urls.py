from django.urls import path

from . import views


app_name = "command_center"

urlpatterns = [
    path("", views.index, name="index"),
    path("alert/<int:pk>/", views.alert_detail, name="alert"),
    path("intervention/<int:pk>/status/", views.intervention_status, name="intervention-status"),
]
