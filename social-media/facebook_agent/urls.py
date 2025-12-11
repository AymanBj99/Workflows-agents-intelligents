# facebook_agent/urls.py
# KEY CHANGES: Updated URLs to include page_pk parameter
from django.contrib.auth import views as auth_views
from django.urls import path, re_path
from . import views

urlpatterns = [
    # Dashboard routes
    path('<int:page_pk>/', views.dashboard, name='dashboard'),
    path('', views.dashboard_redirect, name='dashboard_redirect'),
    
    path('profile/', views.manage_profile, name='manage_profile'),

    # Comments and Messages - NOW WITH PAGE_PK
    path('<int:page_pk>/comments/', views.view_comments, name='view_comments'),
    path('<int:page_pk>/inbox/', views.view_inbox_messages, name='view_inbox_messages'),
    
    # Templates - NOW WITH PAGE_PK
    path('<int:page_pk>/templates/', views.manage_templates, name='manage_templates'),
    path('<int:page_pk>/templates/toggle/<int:template_id>/', views.toggle_template, name='toggle_template'),
    path('<int:page_pk>/templates/delete/<int:template_id>/', views.delete_template, name='delete_template'),
    
    # Calendar - NOW WITH PAGE_PK
    path('<int:page_pk>/calendar/', views.event_calendar, name='event_calendar'),
    
    # Business info
    path('<int:page_pk>/my-info/', views.manage_business_info, name='manage_business_info'),
    # Actions
    path('<int:page_pk>/actions/fetch_all/', views.fetch_all, name='fetch_all'),
    path('actions/process_now/', views.process_now, name='process_now'),
    path('actions/posts-calendar/', views.manage_scheduled_posts, name='manage_scheduled_posts'),

    # CTA forms
    path('cta-form/<str:intent_category>/', views.cta_form, name='cta_form'),
    path('handle-cta-form/', views.handle_cta_form, name='handle_cta_form'),
    
    # Post planning
    re_path(r'planification/(?:(?P<plan_id>\d+)/)?$', views.manage_post_planning, name='manage_post_planning'),

    # Public forms
    path('forms/<str:form_to_show>/', views.public_forms_page, name='public_forms_page'),
    path('forms/thank-you/', views.form_thank_you, name='form_thank_you'),
    path('forms/thank-you/<int:event_id>/', views.form_thank_you, name='form_thank_you'),
    
    # Gallery
    path('<int:page_pk>/gallery/', views.manage_gallery, name='manage_gallery'),
    path('<int:page_pk>/gallery/delete/<int:image_id>/', views.delete_gallery_image, name='delete_gallery_image'),
    path('api/<int:page_pk>/gallery/images/', views.get_gallery_images_api, name='get_gallery_images_api'),
    path('<int:page_pk>/gallery/upload/multiple/', views.upload_gallery_images, name='upload_page_gallery_images'),

    # Program management
    path('upload-programme/', views.upload_program_view, name='upload_program'),
    path('process-program/', views.process_program_view, name='process_program'),
    path('program/delete/<int:program_id>/', views.delete_program_view, name='delete_program'),
    path('program/results/<int:program_id>/', views.program_results, name='program_results'),
    path('program/generate/', views.generate_event_plan, name='generate_event_plan'),
    
    # Event posts
    path("event/posts/<int:event_id>", views.event_posts, name="event_posts"),
    path('events/<int:event_id>/posts/', views.event_posts, name='event_posts'),
    path('event/posts/<int:post_id>/modify/', views.modify_event_post, name='modify_event_post'),
    path('event/posts/<int:post_id>/accept/', views.accept_post, name='accept_post'),
    path('event/posts/<int:post_id>/delete/', views.delete_post, name='delete_post'),
    path('event/posts/<int:post_id>/publish/', views.publish_post, name='publish_post'),
    path('event/posts/<int:post_id>/upload-image/', views.upload_image_event_post, name='upload_image_event_post'),
    path('event/post/<int:post_id>/update/', views.update_event_post, name='update_event_post'),
    path('event/<int:event_pk>/posts/delete-all/', views.delete_all_event_posts, name='delete_all_event_posts'),
    
    # Event inscriptions
    path('events/<int:event_id>/inscrire/', views.event_inscription_form, name='event_inscription_form'),
    path('event/inscription/<int:event_id>/', views.event_inscription_form, name='event_inscription_form'),
    path('inscription/success/<int:inscription_id>/', views.event_inscription_success, name='event_inscription_success'),
    path('inscription/badge/<int:inscription_id>.png', views.generate_badge_image, name='generate_badge_image'),
    
    # Presence confirmation
    path('event/confirm-presence/<int:inscription_id>/', views.confirm_presence_for_event, name='confirm_presence_for_event'),
    path('event/confirm-presence/user/<int:event_id>/', views.confirm_presence_by_user, name='confirm_presence_by_user'),
    
    # Inscriptions dashboard
    path('inscription/', views.inscription_dashboard, name='list_dashboard'),
    path('export-inscriptions-pdf/', views.export_inscriptions_pdf, name='export_inscriptions_pdf'),
    path('export-badges-zip/', views.export_badges_zip, name='export_badges_zip'),
    
    path('api/v2/public/programs/', views.api_v2_get_programs, name='api_v2_get_programs'),
    path('api/v2/public/programs/<int:program_id>/events/', views.api_v2_get_program_events, name='api_v2_get_program_events'),
    path('api/v2/public/events/<int:event_id>/', views.api_v2_get_event_details, name='api_v2_get_event_details'),
    path('api/v2/public/inscriptions/mark_present/', views.api_v2_mark_present, name='api_v2_mark_present'),
]