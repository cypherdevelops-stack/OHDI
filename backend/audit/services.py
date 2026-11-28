from .models import AuditEvent

def record_event(*, user=None, action, obj=None, summary="", metadata=None):
    return AuditEvent.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        object_type=obj.__class__.__name__ if obj is not None else "",
        object_id=str(obj.pk) if obj is not None and getattr(obj, "pk", None) else "",
        summary=summary,
        metadata=metadata or {},
    )
