# SGCM

SGCM is a Django web application for managing marriage applications submitted by National Gendarmerie personnel.

## Features

- Applicant self-registration and login
- Marriage application submission and tracking
- Document upload, download, verification, and deletion controls
- Administrative officer review workflow with approve, reject, review, and request-information statuses
- Administrator dashboard for users, applications, documents, and audit activity
- Django admin integration for advanced platform management
- Role-based access control and audit logging

## Roles

- **Applicant:** submits and tracks personal applications and documents.
- **Administrative Officer:** reviews applications and verifies documents.
- **Administrator:** manages users and monitors platform activity.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

Django administration is available at `/admin/`. The custom administrator console is at `/admin-console/`.

## Demo accounts

For local development only, the following accounts can be created manually or by an administrator:

- Administrator: access `/admin-console/` and `/admin/`
- Officer: review applications from the dashboard
- Applicant: submit and track applications

Do not use simple passwords in production.
