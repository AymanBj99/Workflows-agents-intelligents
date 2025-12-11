# apps/urls.py (formerly landing_page/urls.py)

from django.urls import path
from . import views

urlpatterns = [
    # Changed from 'manage/' to '' so it becomes the default page after login
    path('', views.home, name='home'),
    path('edit/<int:pk>/', views.edit_page, name='edit_page'),
    path('delete/<int:pk>/', views.delete_page, name='delete_page'),
    path('email/configure/', views.configure_email, name='configure_email'),
    path('page/<int:page_pk>/members/', views.manage_members, name='manage_members'),
    path('page/<int:page_pk>/members/update/', views.update_member, name='update_member'),
    path('page/<int:page_pk>/members/create-user/', views.create_member_user, name='create_member_user'),
]