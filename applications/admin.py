from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import AuditLog, MarriageApplication, MarriageDocument, Profile


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = 'SGCM profile'
    fields = ('role', 'personnel_number', 'rank', 'unit', 'phone', 'birth_date')
    extra = 0


admin.site.unregister(User)


@admin.register(User)
class SGCMUserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'user', 'role', 'personnel_number', 'rank', 'unit')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'personnel_number')


class MarriageDocumentInline(admin.TabularInline):
    model = MarriageDocument
    extra = 0
    readonly_fields = ('uploaded_at', 'uploaded_by', 'verified_by', 'verified_at')
    fields = ('document_name', 'document_type', 'file', 'is_verified', 'uploaded_by', 'uploaded_at')


@admin.register(MarriageApplication)
class MarriageApplicationAdmin(admin.ModelAdmin):
    list_display = ('reference', 'applicant', 'spouse_full_name', 'status', 'submitted_at', 'reviewed_by', 'reviewed_at')
    list_filter = ('status', 'marriage_type')
    search_fields = ('reference', 'applicant__username', 'applicant__first_name', 'applicant__last_name', 'spouse_full_name')
    readonly_fields = ('reference', 'submitted_at', 'created_at', 'updated_at')
    inlines = [MarriageDocumentInline]
    fieldsets = (
        ('Applicant and reference', {'fields': ('applicant', 'reference', 'status')}),
        ('Spouse details', {'fields': ('spouse_full_name', 'spouse_date_of_birth', 'spouse_place_of_birth', 'spouse_unit', 'spouse_rank')}),
        ('Application', {'fields': ('marriage_type', 'proposed_marriage_date', 'application_notes')}),
        ('Review', {'fields': ('submitted_at', 'reviewed_by', 'reviewed_at', 'decision_note', 'decision_reason')}),
        ('Dates', {'fields': ('created_at', 'updated_at')}),
    )


@admin.register(MarriageDocument)
class MarriageDocumentAdmin(admin.ModelAdmin):
    list_display = ('document_name', 'application', 'document_type', 'uploaded_by', 'uploaded_at', 'is_verified')
    list_filter = ('document_type', 'is_verified')
    search_fields = ('document_name', 'application__reference', 'application__applicant__username')
    readonly_fields = ('uploaded_at', 'verified_at')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'action', 'object_type', 'object_id')
    list_filter = ('action', 'object_type')
    search_fields = ('user__username', 'action', 'details')
    readonly_fields = ('user', 'action', 'object_type', 'object_id', 'details', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_staff

    def has_change_permission(self, request, obj=None):
        return False
