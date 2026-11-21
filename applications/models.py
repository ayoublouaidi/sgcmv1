import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Profile(models.Model):
    ROLE_CHOICES = [
        ('applicant', 'Applicant'),
        ('officer', 'Administrative Officer'),
        ('administrator', 'Administrator'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='applicant')
    personnel_number = models.CharField(max_length=50, unique=True, null=True, blank=True)
    rank = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__last_name', 'user__first_name']

    def save(self, *args, **kwargs):
        if self.personnel_number == '':
            self.personnel_number = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.user.get_full_name() or self.user.username} ({self.get_role_display()})'

    @property
    def display_name(self):
        return self.user.get_full_name() or self.user.username


class MarriageApplication(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('under_review', 'Under Review'),
        ('additional_info_required', 'Additional Information Required'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('withdrawn', 'Withdrawn'),
    ]

    MARRIAGE_TYPE_CHOICES = [
        ('civil', 'Civil marriage'),
        ('religious', 'Religious marriage'),
        ('military_union', 'Military union'),
        ('other', 'Other'),
    ]

    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='marriage_applications')
    reference = models.CharField(max_length=32, unique=True, editable=False)
    spouse_full_name = models.CharField(max_length=150)
    spouse_date_of_birth = models.DateField(null=True, blank=True)
    spouse_place_of_birth = models.CharField(max_length=150, blank=True)
    spouse_unit = models.CharField(max_length=150, blank=True)
    spouse_rank = models.CharField(max_length=80, blank=True)
    marriage_type = models.CharField(max_length=30, choices=MARRIAGE_TYPE_CHOICES, default='civil')
    proposed_marriage_date = models.DateField(null=True, blank=True)
    application_notes = models.TextField(blank=True)
    status = models.CharField(max_length=35, choices=STATUS_CHOICES, default='submitted', db_index=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_marriage_applications',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True)
    decision_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.reference} - {self.applicant.get_full_name() or self.applicant.username}'

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f'SGCM-{timezone.now().strftime("%Y")}-{uuid.uuid4().hex[:8].upper()}'
        if self.status == 'submitted' and not self.submitted_at:
            self.submitted_at = timezone.now()
        super().save(*args, **kwargs)

    @property
    def is_editable(self):
        return self.status in {'draft', 'additional_info_required', 'rejected'}

    @property
    def is_final(self):
        return self.status in {'approved', 'rejected', 'withdrawn'}


class MarriageDocument(models.Model):
    DOCUMENT_TYPE_CHOICES = [
        ('identity', 'Identity document'),
        ('birth_certificate', 'Birth certificate'),
        ('military_certificate', 'Military certificate'),
        ('marriage_document', 'Marriage document'),
        ('medical', 'Medical document'),
        ('photo', 'Photograph'),
        ('other', 'Other'),
    ]

    application = models.ForeignKey(MarriageApplication, on_delete=models.CASCADE, related_name='documents')
    document_name = models.CharField(max_length=180)
    document_type = models.CharField(max_length=30, choices=DOCUMENT_TYPE_CHOICES, default='other')
    file = models.FileField(upload_to='marriage_documents/%Y/%m/')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_marriage_documents',
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f'{self.document_name} ({self.application.reference})'


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=80, db_index=True)
    object_type = models.CharField(max_length=80, blank=True)
    object_id = models.CharField(max_length=80, blank=True)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.action} by {self.user or "system"} at {self.created_at}'
