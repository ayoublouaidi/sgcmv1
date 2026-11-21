import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings

from .models import MarriageApplication, MarriageDocument, Profile


User = get_user_model()


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class SGCMWorkflowTests(TestCase):
    def setUp(self):
        self.applicant = User.objects.create_user('applicant', 'applicant@example.com', 'Applicant@123', first_name='Test', last_name='Applicant')
        Profile.objects.update_or_create(user=self.applicant, defaults={'role': 'applicant', 'personnel_number': 'NG-001'})
        self.officer = User.objects.create_user('officer', 'officer@example.com', 'Officer@123', first_name='Review', last_name='Officer')
        Profile.objects.update_or_create(user=self.officer, defaults={'role': 'officer'})
        self.admin = User.objects.create_superuser('admin', 'admin@example.com', 'Admin@123')
        Profile.objects.update_or_create(user=self.admin, defaults={'role': 'administrator'})

    def test_applicant_submission_document_and_review(self):
        client = Client()
        self.assertTrue(client.login(username='applicant', password='Applicant@123'))
        response = client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)

        response = client.post('/applications/new/', {
            'spouse_full_name': 'Example Spouse',
            'spouse_date_of_birth': '1995-01-01',
            'spouse_place_of_birth': 'Algiers',
            'marriage_type': 'civil',
            'proposed_marriage_date': '2026-12-01',
            'application_notes': 'Test application',
        })
        self.assertEqual(response.status_code, 302)
        application = MarriageApplication.objects.get(applicant=self.applicant)
        self.assertTrue(application.reference.startswith('SGCM-'))

        response = client.post(f'/applications/{application.pk}/documents/upload/', {
            'document_name': 'Identity card',
            'document_type': 'identity',
            'file': SimpleUploadedFile('id.pdf', b'%PDF-1.4 test', content_type='application/pdf'),
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(MarriageDocument.objects.count(), 1)

        self.assertTrue(client.login(username='officer', password='Officer@123'))
        response = client.post(f'/applications/{application.pk}/review/', {
            'status': 'approved',
            'decision_note': 'Documents verified.',
            'decision_reason': 'File complete.',
        })
        self.assertEqual(response.status_code, 302)
        application.refresh_from_db()
        self.assertEqual(application.status, 'approved')
        self.assertEqual(application.reviewed_by, self.officer)

    def test_admin_console_permissions(self):
        client = Client()
        self.assertTrue(client.login(username='applicant', password='Applicant@123'))
        self.assertEqual(client.get('/admin-console/').status_code, 403)

        self.assertTrue(client.login(username='admin', password='Admin@123'))
        self.assertEqual(client.get('/admin-console/').status_code, 200)
        self.assertEqual(client.get('/admin-console/users/').status_code, 200)
        self.assertEqual(client.get('/admin/').status_code, 200)
