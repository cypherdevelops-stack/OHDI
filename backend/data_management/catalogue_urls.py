from django.urls import path

from . import catalogue_views

app_name = "catalogue"

urlpatterns = [
    path("", catalogue_views.catalogue, name="index"),
    path("indicators/new/", catalogue_views.indicator_create, name="indicator_create"),
    path("indicators/<int:pk>/edit/", catalogue_views.indicator_edit, name="indicator_edit"),
    path("rules/new/", catalogue_views.rule_create, name="rule_create"),
    path("rules/<int:pk>/edit/", catalogue_views.rule_edit, name="rule_edit"),
]
