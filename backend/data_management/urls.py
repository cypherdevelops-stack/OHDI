from django.urls import path
from . import views
app_name = "submissions"
urlpatterns = [
    path("", views.submission_list, name="list"),
    path("import/", views.submission_import, name="import"),
    path("import-jobs/<int:pk>/", views.import_job_detail, name="job_detail"),
    path("<int:pk>/", views.submission_detail, name="detail"),
]
