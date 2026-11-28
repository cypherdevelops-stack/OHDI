from django.urls import path

from . import views

app_name = "integrations"

urlpatterns = [
    path("", views.integration_index, name="index"),
    path("new/", views.integration_create, name="create"),
    path("<int:pk>/", views.integration_detail, name="detail"),
    path("<int:pk>/edit/", views.integration_edit, name="edit"),
    path("<int:pk>/authorize/", views.integration_authorize, name="authorize"),
    path("<int:pk>/deauthorize/", views.integration_deauthorize, name="deauthorize"),
    path("mappings/new/", views.mapping_create, name="mapping_create"),
    path("mappings/<int:pk>/edit/", views.mapping_edit, name="mapping_edit"),
    path("<int:endpoint_pk>/export/<int:submission_pk>/", views.integration_export, name="export"),
]
