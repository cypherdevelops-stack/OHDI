from django.urls import path

from . import dictionary_views

app_name = "dictionary"

urlpatterns = [
    path("", dictionary_views.dictionary_index, name="index"),
    path("new/", dictionary_views.dictionary_create, name="create"),
    path("<int:pk>/", dictionary_views.dictionary_detail, name="detail"),
    path("<int:pk>/edit/", dictionary_views.dictionary_edit, name="edit"),
    path("<int:pk>/new-version/", dictionary_views.dictionary_new_version, name="new_version"),
    path("<int:pk>/publish/", dictionary_views.dictionary_publish, name="publish"),
    path("<int:pk>/retire/", dictionary_views.dictionary_retire, name="retire"),
]
