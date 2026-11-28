from .models import Facility


def facilities_for_user(user):
    """Return the facility queryset visible to a user; fail closed if scope is missing."""
    qs = Facility.objects.select_related("sub_county", "sub_county__county").filter(is_active=True)
    if user.is_superuser or user.role == "SYSTEM_ADMIN":
        return qs
    if user.role == "COUNTY_ADMIN" or user.role == "DATA_ANALYST":
        return qs.filter(sub_county__county=user.county) if user.county_id else qs.none()
    if user.role == "SUBCOUNTY_ADMIN":
        return qs.filter(sub_county=user.sub_county) if user.sub_county_id else qs.none()
    if user.role in {"FACILITY_ADMIN", "DATA_OFFICER"}:
        return qs.filter(pk=user.facility_id) if user.facility_id else qs.none()
    if user.role == "READ_ONLY":
        if user.facility_id:
            return qs.filter(pk=user.facility_id)
        if user.sub_county_id:
            return qs.filter(sub_county_id=user.sub_county_id)
        if user.county_id:
            return qs.filter(sub_county__county_id=user.county_id)
        return qs.none()
    return qs.none()


def can_access_facility(user, facility):
    return facilities_for_user(user).filter(pk=facility.pk).exists()
