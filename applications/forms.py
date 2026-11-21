from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import MarriageApplication, MarriageDocument, Profile


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=30, required=True)
    last_name = forms.CharField(max_length=30, required=True)
    email = forms.EmailField(required=True)
    personnel_number = forms.CharField(max_length=50, required=False)
    rank = forms.CharField(max_length=80, required=False)
    unit = forms.CharField(max_length=120, required=False)
    phone = forms.CharField(max_length=30, required=False)
    birth_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')


class ApplicationForm(forms.ModelForm):
    class Meta:
        model = MarriageApplication
        fields = [
            'spouse_full_name',
            'spouse_date_of_birth',
            'spouse_place_of_birth',
            'spouse_unit',
            'spouse_rank',
            'marriage_type',
            'proposed_marriage_date',
            'application_notes',
        ]
        widgets = {
            'spouse_date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'proposed_marriage_date': forms.DateInput(attrs={'type': 'date'}),
            'application_notes': forms.Textarea(attrs={'rows': 5}),
        }


class DocumentForm(forms.ModelForm):
    class Meta:
        model = MarriageDocument
        fields = ['document_name', 'document_type', 'file']
        widgets = {
            'file': forms.ClearableFileInput(attrs={'accept': '.pdf,.jpg,.jpeg,.png'}),
        }

    def clean_file(self):
        uploaded_file = self.cleaned_data.get('file')
        if not uploaded_file:
            return uploaded_file
        allowed_extensions = {'.pdf', '.jpg', '.jpeg', '.png'}
        extension = uploaded_file.name[uploaded_file.name.rfind('.'):].lower() if '.' in uploaded_file.name else ''
        if extension not in allowed_extensions:
            raise forms.ValidationError('Only PDF, JPG, JPEG, and PNG files are allowed.')
        if uploaded_file.size > 10 * 1024 * 1024:
            raise forms.ValidationError('Files must be 10 MB or smaller.')
        return uploaded_file


class ReviewForm(forms.Form):
    status = forms.ChoiceField(choices=[
        ('under_review', 'Under review'),
        ('additional_info_required', 'Additional information required'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ])
    decision_note = forms.CharField(widget=forms.Textarea(attrs={'rows': 4}), required=False)
    decision_reason = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}), required=False)


class AdminUserForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(), required=False)
    password_confirm = forms.CharField(widget=forms.PasswordInput(render_value=False), required=False)
    profile_role = forms.ChoiceField(choices=[
        ('applicant', 'Applicant'),
        ('officer', 'Administrative Officer'),
        ('administrator', 'Administrator'),
    ])
    personnel_number = forms.CharField(max_length=50, required=False)
    rank = forms.CharField(max_length=80, required=False)
    unit = forms.CharField(max_length=120, required=False)
    phone = forms.CharField(max_length=30, required=False)
    birth_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    is_active = forms.BooleanField(required=False, initial=True)
    is_staff = forms.BooleanField(required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'is_staff')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['is_staff'].required = False
        if self.instance.pk:
            self.fields['is_active'].initial = self.instance.is_active
            self.fields['is_staff'].initial = self.instance.is_staff
        else:
            self.fields['is_active'].initial = True
        if self.instance and hasattr(self.instance, 'profile'):
            profile = self.instance.profile
            self.fields['profile_role'].initial = profile.role
            self.fields['personnel_number'].initial = profile.personnel_number
            self.fields['rank'].initial = profile.rank
            self.fields['unit'].initial = profile.unit
            self.fields['phone'].initial = profile.phone
            self.fields['birth_date'].initial = profile.birth_date

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        password_confirm = cleaned.get('password_confirm')
        if bool(password) != bool(password_confirm):
            raise forms.ValidationError('Password and password confirmation must both be provided.')
        if password and password != password_confirm:
            raise forms.ValidationError('Passwords do not match.')
        if not self.instance.pk and not password:
            raise forms.ValidationError('A password is required when creating a user.')
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_active = self.cleaned_data['is_active']
        if self.cleaned_data['password']:
            user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.role = self.cleaned_data['profile_role']
            profile.personnel_number = self.cleaned_data['personnel_number']
            profile.rank = self.cleaned_data['rank']
            profile.unit = self.cleaned_data['unit']
            profile.phone = self.cleaned_data['phone']
            profile.birth_date = self.cleaned_data['birth_date']
            profile.save()
            if profile.role == 'administrator':
                user.is_staff = True
                user.save(update_fields=['is_staff'])
        return user
