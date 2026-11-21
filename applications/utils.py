from .models import AuditLog, Profile


def get_profile(user):
    if not user or not user.is_authenticated:
        return None
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile


def user_role(user):
    profile = get_profile(user)
    return profile.role if profile else 'applicant'


def can_review(user):
    profile = get_profile(user)
    return bool(user and user.is_authenticated and profile and profile.role in {'officer', 'administrator'})


def is_administrator(user):
    profile = get_profile(user)
    return bool(user and user.is_authenticated and profile and profile.role == 'administrator')


def is_applicant(user):
    profile = get_profile(user)
    return bool(user and user.is_authenticated and profile and profile.role == 'applicant')


def audit(user, action, obj=None, details=''):
    AuditLog.objects.create(
        user=user if user and user.is_authenticated else None,
        action=action,
        object_type=obj.__class__.__name__ if obj else '',
        object_id=str(obj.pk) if obj and obj.pk else '',
        details=details,
    )
