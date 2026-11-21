from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.SGCMLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('applications/', views.application_list, name='application_list'),
    path('applications/new/', views.application_create, name='application_create'),
    path('applications/<int:pk>/', views.application_detail, name='application_detail'),
    path('applications/<int:pk>/edit/', views.application_edit, name='application_edit'),
    path('applications/<int:pk>/withdraw/', views.application_withdraw, name='application_withdraw'),
    path('applications/<int:application_pk>/documents/upload/', views.document_upload, name='document_upload'),
    path('documents/<int:document_pk>/download/', views.document_download, name='document_download'),
    path('documents/<int:document_pk>/delete/', views.document_delete, name='document_delete'),
    path('documents/<int:document_pk>/verify/', views.document_verify, name='document_verify'),
    path('applications/<int:application_pk>/review/', views.review_application, name='review_application'),
    path('admin-console/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-console/users/', views.admin_user_list, name='admin_user_list'),
    path('admin-console/users/new/', views.admin_user_create, name='admin_user_create'),
    path('admin-console/users/<int:user_pk>/edit/', views.admin_user_edit, name='admin_user_edit'),
    path('admin-console/users/<int:user_pk>/toggle/', views.admin_user_toggle, name='admin_user_toggle'),
]
