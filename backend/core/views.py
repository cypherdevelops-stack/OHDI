from django.shortcuts import redirect, render
from django.contrib.auth.decorators import login_required
from analytics.services import build_dashboard_context


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "home.html")


@login_required
def dashboard(request):
    context = build_dashboard_context(request.user)
    return render(request, "dashboard.html", context)
