from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from .access import facilities_for_user
from .models import Facility
from data_management.models import FacilitySubmission

@login_required
def facility_list(request):
    facilities = facilities_for_user(request.user)
    search = request.GET.get("q", "").strip()
    if search:
        facilities = facilities.filter(name__icontains=search) | facilities.filter(code__icontains=search)
    return render(request, "facilities/list.html", {"facilities": facilities.distinct(), "search": search})

@login_required
def facility_detail(request, pk):
    facility = get_object_or_404(facilities_for_user(request.user), pk=pk)
    submissions = FacilitySubmission.objects.filter(facility=facility).select_related("period").order_by("-period__year", "-period__month")[:12]
    return render(request, "facilities/detail.html", {"facility": facility, "submissions": submissions})
