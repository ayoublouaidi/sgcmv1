def role_context(request):
    role = 'guest'
    if request.user.is_authenticated:
        try:
            role = request.user.profile.role
        except Exception:
            role = 'applicant'
    return {'user_role': role}
