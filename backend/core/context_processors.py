from django.conf import settings


def product_mode(request):
    mode = getattr(settings, "OHDI_DATA_MODE", "synthetic").lower()
    return {"ohdi_data_mode": mode, "is_synthetic_data": mode != "production"}
