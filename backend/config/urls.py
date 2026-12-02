from django.contrib import admin
from django.urls import include, path
from django.contrib.auth import views as auth_views
from core import views as core_views
from accounts import views as account_views
from accounts.forms import LoginForm

urlpatterns = [
    path("", core_views.home, name="home"),
    path("healthz/", core_views.healthz, name="healthz"),
    path("ping", core_views.ping, name="ping"),
    path("ping/", core_views.ping, name="ping-slash"),
    path("command-center/", include("command_center.urls")),
    path("anomalies/", include("quality.urls")),
    path("monitoring/", core_views.monitoring, name="monitoring"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html", authentication_form=LoginForm), name="login"),
    path("signup/", account_views.signup, name="signup"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("dashboard/", core_views.dashboard, name="dashboard"),
    path("facilities/", include("facilities.urls")),
    path("submissions/", include("data_management.urls")),
    path("catalogue/", include("data_management.catalogue_urls")),
    path("data-dictionary/", include("data_management.dictionary_urls")),
    path("integrations/", include("integrations.urls")),
    path("reports/", include("reports.urls")),
    path("api/", include("api.urls")),
    path("admin/", admin.site.urls),
]
