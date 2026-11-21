from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import AdminUserForm, ApplicationForm, DocumentForm, RegisterForm, ReviewForm
from .models import AuditLog, MarriageApplication, MarriageDocument
from .utils import audit, can_review, get_profile, is_administrator, is_applicant


def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'applications/home.html')


def register(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            profile = user.profile
            profile.personnel_number = form.cleaned_data['personnel_number']
            profile.rank = form.cleaned_data['rank']
            profile.unit = form.cleaned_data['unit']
            profile.phone = form.cleaned_data['phone']
            profile.birth_date = form.cleaned_data['birth_date']
            profile.save()
            audit(user, 'user_registered', user, 'Self-service applicant registration')
            login(request, user)
            messages.success(request, 'Your account was created successfully.')
            return redirect('dashboard')
    else:
        form = RegisterForm()
    return render(request, 'applications/register.html', {'form': form})


class SGCMLoginView(LoginView):
    template_name = 'applications/login.html'
    redirect_authenticated_user = True


def dashboard(request):
    profile = get_profile(request.user)
    context = {'profile': profile}

    if profile.role == 'applicant':
        applications = MarriageApplication.objects.filter(applicant=request.user).prefetch_related('documents')
        context.update({
            'applications': applications[:5],
            'total_applications': applications.count(),
            'submitted_count': applications.filter(status='submitted').count(),
            'under_review_count': applications.filter(status__in=['under_review', 'additional_info_required']).count(),
            'approved_count': applications.filter(status='approved').count(),
            'rejected_count': applications.filter(status='rejected').count(),
            'document_count': MarriageDocument.objects.filter(application__applicant=request.user).count(),
        })
    elif profile.role in {'officer', 'administrator'}:
        applications = MarriageApplication.objects.select_related('applicant', 'reviewed_by').prefetch_related('documents')
        status_counts = applications.aggregate(
            submitted=Count('pk', filter=Q(status='submitted')),
            under_review=Count('pk', filter=Q(status='under_review')),
            additional_info=Count('pk', filter=Q(status='additional_info_required')),
            approved=Count('pk', filter=Q(status='approved')),
            rejected=Count('pk', filter=Q(status='rejected')),
        )
        context.update({
            'applications': applications[:8],
            'status_counts': status_counts,
            'pending_count': applications.filter(status__in=['submitted', 'under_review', 'additional_info_required']).count(),
            'user_count': User.objects.filter(is_active=True).count(),
            'document_count': MarriageDocument.objects.count(),
            'recent_audit': AuditLog.objects.select_related('user')[:8] if profile.role == 'administrator' else [],
        })
    else:
        raise PermissionDenied

    return render(request, 'applications/dashboard.html', context)



@login_required
def application_list(request):
    profile = get_profile(request.user)
    applications = MarriageApplication.objects.select_related('applicant', 'reviewed_by').prefetch_related('documents')
    if profile.role == 'applicant':
        applications = applications.filter(applicant=request.user)

    status = request.GET.get('status', '')
    search = request.GET.get('q', '').strip()
    if status:
        applications = applications.filter(status=status)
    if search:
        applications = applications.filter(
            Q(reference__icontains=search)
            | Q(applicant__first_name__icontains=search)
            | Q(applicant__last_name__icontains=search)
            | Q(spouse_full_name__icontains=search)
        )

    return render(request, 'applications/application_list.html', {
        'applications': applications.distinct(),
        'status': status,
        'search': search,
        'is_reviewer': can_review(request.user),
        'application_status_choices': MarriageApplication.STATUS_CHOICES,
    })


@login_required
def application_detail(request, pk):
    application = get_object_or_404(
        MarriageApplication.objects.select_related('applicant', 'reviewed_by').prefetch_related('documents__uploaded_by', 'documents__verified_by'),
        pk=pk,
    )
    profile = get_profile(request.user)
    is_owner = application.applicant_id == request.user.id
    reviewer = can_review(request.user)
    if not is_owner and not reviewer:
        raise PermissionDenied

    context = {
        'application': application,
        'profile': profile,
        'is_owner': is_owner,
        'is_reviewer': reviewer,
        'document_form': DocumentForm(),
        'review_form': ReviewForm(),
        'can_edit': is_owner and application.is_editable,
        'can_upload': is_owner and not application.is_final,
    }
    return render(request, 'applications/application_detail.html', context)


@login_required
def application_create(request):
    profile = get_profile(request.user)
    if profile.role != 'applicant':
        raise PermissionDenied

    if request.method == 'POST':
        form = ApplicationForm(request.POST)
        if form.is_valid():
            application = form.save(commit=False)
            application.applicant = request.user
            application.status = 'submitted'
            application.submitted_at = timezone.now()
            application.save()
            audit(request.user, 'application_submitted', application, f'Marriage application {application.reference} submitted')
            messages.success(request, f'Application {application.reference} was submitted successfully.')
            return redirect('application_detail', pk=application.pk)
    else:
        form = ApplicationForm()

    return render(request, 'applications/application_form.html', {'form': form, 'title': 'New marriage application'})


@login_required
def application_edit(request, pk):
    application = get_object_or_404(MarriageApplication, pk=pk, applicant=request.user)
    if not application.is_editable:
        messages.error(request, 'This application can no longer be edited.')
        return redirect('application_detail', pk=application.pk)

    if request.method == 'POST':
        form = ApplicationForm(request.POST, instance=application)
        if form.is_valid():
            application = form.save(commit=False)
            application.status = 'submitted'
            application.submitted_at = timezone.now()
            application.reviewed_by = None
            application.reviewed_at = None
            application.decision_note = ''
            application.decision_reason = ''
            application.save()
            audit(request.user, 'application_resubmitted', application, f'Marriage application {application.reference} updated and resubmitted')
            messages.success(request, f'Application {application.reference} was updated and resubmitted.')
            return redirect('application_detail', pk=application.pk)
    else:
        form = ApplicationForm(instance=application)

    return render(request, 'applications/application_form.html', {'form': form, 'title': f'Edit {application.reference}', 'application': application})


@login_required
@require_POST
def application_withdraw(request, pk):
    application = get_object_or_404(MarriageApplication, pk=pk, applicant=request.user)
    if application.is_final:
        messages.error(request, 'This application is already finalized.')
        return redirect('application_detail', pk=application.pk)
    application.status = 'withdrawn'
    application.reviewed_by = request.user
    application.reviewed_at = timezone.now()
    application.decision_note = 'Withdrawn by applicant.'
    application.save()
    audit(request.user, 'application_withdrawn', application, application.reference)
    messages.success(request, 'Application withdrawn.')
    return redirect('application_detail', pk=application.pk)


@login_required
def document_upload(request, application_pk):
    application = get_object_or_404(MarriageApplication, pk=application_pk)
    profile = get_profile(request.user)
    if application.applicant_id != request.user.id and not can_review(request.user):
        raise PermissionDenied
    if application.is_final:
        messages.error(request, 'Documents cannot be added to a finalized application.')
        return redirect('application_detail', pk=application.pk)

    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.application = application
            document.uploaded_by = request.user
            document.save()
            audit(request.user, 'document_uploaded', document, f'{document.document_name} uploaded for {application.reference}')
            messages.success(request, 'Document uploaded successfully.')
            return redirect('application_detail', pk=application.pk)
    else:
        form = DocumentForm()

    return render(request, 'applications/document_upload.html', {'form': form, 'application': application, 'profile': profile})


@login_required
def document_download(request, document_pk):
    document = get_object_or_404(MarriageDocument.objects.select_related('application__applicant'), pk=document_pk)
    application = document.application
    if application.applicant_id != request.user.id and not can_review(request.user):
        raise PermissionDenied
    if not document.file:
        raise Http404('Document file is missing.')
    return FileResponse(document.file.open('rb'), as_attachment=True, filename=document.file.name.split('/')[-1])


@login_required
@require_POST
def document_delete(request, document_pk):
    document = get_object_or_404(MarriageDocument.objects.select_related('application__applicant'), pk=document_pk)
    application = document.application
    is_owner = application.applicant_id == request.user.id
    reviewer = can_review(request.user)
    if not ((is_owner and not application.is_final) or reviewer):
        raise PermissionDenied
    audit(request.user, 'document_deleted', document, f'{document.document_name} removed from {application.reference}')
    document.file.delete(save=False)
    document.delete()
    messages.success(request, 'Document deleted.')
    return redirect('application_detail', pk=application.pk)


@login_required
@require_POST
def document_verify(request, document_pk):
    if not can_review(request.user):
        raise PermissionDenied
    document = get_object_or_404(MarriageDocument, pk=document_pk)
    document.is_verified = not document.is_verified
    document.verified_by = request.user if document.is_verified else None
    document.verified_at = timezone.now() if document.is_verified else None
    document.verification_note = request.POST.get('verification_note', document.verification_note)
    document.save()
    audit(request.user, 'document_verified' if document.is_verified else 'document_unverified', document, document.verification_note)
    messages.success(request, 'Document verification updated.')
    return redirect('application_detail', pk=document.application.pk)


@login_required
@require_POST
def review_application(request, application_pk):
    if not can_review(request.user):
        raise PermissionDenied
    application = get_object_or_404(MarriageApplication, pk=application_pk)
    if application.is_final:
        messages.error(request, 'Finalized applications cannot be reviewed again.')
        return redirect('application_detail', pk=application.pk)
    form = ReviewForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Please choose a valid review decision.')
        return redirect('application_detail', pk=application.pk)

    application.status = form.cleaned_data['status']
    application.reviewed_by = request.user
    application.reviewed_at = timezone.now()
    application.decision_note = form.cleaned_data['decision_note']
    application.decision_reason = form.cleaned_data['decision_reason']
    application.save()
    audit(request.user, f'application_{application.status}', application, application.decision_reason or application.decision_note)
    messages.success(request, f'Application {application.reference} marked as {application.get_status_display()}.')
    return redirect('application_detail', pk=application.pk)


@login_required
def admin_dashboard(request):
    if not is_administrator(request.user):
        raise PermissionDenied

    user_roles = User.objects.filter(is_active=True).values('profile__role').annotate(total=Count('pk'))
    applications = MarriageApplication.objects.all()
    context = {
        'profile': get_profile(request.user),
        'user_roles': {item['profile__role']: item['total'] for item in user_roles},
        'total_users': User.objects.count(),
        'total_applications': applications.count(),
        'status_counts': applications.values('status').annotate(total=Count('pk')).order_by('status'),
        'total_documents': MarriageDocument.objects.count(),
        'verified_documents': MarriageDocument.objects.filter(is_verified=True).count(),
        'recent_audit': AuditLog.objects.select_related('user')[:15],
    }
    return render(request, 'applications/admin_dashboard.html', context)


@login_required
def admin_user_list(request):
    if not is_administrator(request.user):
        raise PermissionDenied
    users = User.objects.select_related('profile').order_by('last_name', 'first_name', 'username')
    return render(request, 'applications/admin_user_list.html', {'users': users})


@login_required
def admin_user_create(request):
    if not is_administrator(request.user):
        raise PermissionDenied
    if request.method == 'POST':
        form = AdminUserForm(request.POST)
        if form.is_valid():
            user = form.save()
            audit(request.user, 'user_created', user, f'Created user {user.username}')
            messages.success(request, f'User {user.username} was created.')
            return redirect('admin_user_list')
    else:
        form = AdminUserForm()
    return render(request, 'applications/admin_user_form.html', {'form': form, 'title': 'Create user'})


@login_required
def admin_user_edit(request, user_pk):
    if not is_administrator(request.user):
        raise PermissionDenied
    target = get_object_or_404(User.objects.select_related('profile'), pk=user_pk)
    if target == request.user and request.method == 'POST' and not request.POST.get('is_active'):
        messages.error(request, 'You cannot deactivate your own account.')
        return redirect('admin_user_edit', user_pk=user_pk)

    if request.method == 'POST':
        form = AdminUserForm(request.POST, instance=target)
        if form.is_valid():
            user = form.save()
            audit(request.user, 'user_updated', user, f'Updated user {user.username}')
            messages.success(request, f'User {user.username} was updated.')
            return redirect('admin_user_list')
    else:
        form = AdminUserForm(instance=target)
    return render(request, 'applications/admin_user_form.html', {'form': form, 'title': f'Edit {target.get_full_name() or target.username}', 'target_user': target})


@login_required
@require_POST
def admin_user_toggle(request, user_pk):
    if not is_administrator(request.user):
        raise PermissionDenied
    target = get_object_or_404(User, pk=user_pk)
    if target == request.user:
        messages.error(request, 'You cannot deactivate your own account.')
        return redirect('admin_user_list')
    target.is_active = not target.is_active
    target.save(update_fields=['is_active'])
    audit(request.user, 'user_activated' if target.is_active else 'user_deactivated', target, target.username)
    messages.success(request, f'User {target.username} was {"activated" if target.is_active else "deactivated"}.')
    return redirect('admin_user_list')
