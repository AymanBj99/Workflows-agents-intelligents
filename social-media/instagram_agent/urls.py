# instagram_agent/urls.py

from django.urls import path, re_path
from . import views

app_name = 'instagram_agent'  # Define app_name for namespacing

urlpatterns = [
    # --- Core Views ---
    path('', views.dashboard_redirect, name='dashboard_redirect'), # Redirect to the first available IG page or home
    path('<int:page_pk>/', views.dashboard, name='dashboard'), # Main dashboard for a specific IG page
    path('comments/<int:page_pk>/', views.view_comments, name='view_comments'), # View comments for a page
    path('inbox/<int:page_pk>/', views.view_inbox_messages, name='view_inbox_messages'), # View DMs for a page

    # --- Settings & Configuration ---
    path('templates/<int:page_pk>/', views.manage_templates, name='manage_templates'), # Template list/add
    path('templates/edit/<int:template_pk>/', views.edit_template, name='edit_template'), # Edit template (POST)
    path('templates/delete/<int:template_pk>/', views.delete_template, name='delete_template'), # Delete template (POST)
    # Note: Toggle might be better handled via AJAX/POST on the manage_templates page itself

    path('business-info/', views.manage_business_info, name='manage_business_info'), # Manage user's business info

    # --- Manual Actions ---
    path('actions/fetch_all/<int:page_pk>/', views.fetch_all, name='fetch_all'), # Manual fetch comments/DMs
    path('actions/process_now/<int:page_pk>/', views.process_now, name='process_now'), # Manual AI processing run

    # --- Event Program & Post Planning ---
    path('programs/', views.upload_program, name='upload_program'), # List programs, upload new
    path('programs/process/', views.process_program_view, name='process_program'), # Handle file upload POST
    path('programs/results/<int:program_id>/', views.program_results, name='program_results'), # View extracted events
    path('programs/delete/<int:program_id>/', views.delete_program, name='delete_program'), # Delete program
    path('events/<int:event_pk>/posts/', views.event_posts, name='event_posts'), # View/manage posts for an event
    path('events/post/<int:post_id>/update/', views.update_event_post, name='update_event_post'), # Update specific post (POST)
    path('events/post/<int:post_id>/delete/', views.delete_post, name='delete_post'), # Delete specific post (POST)
    path('events/post/<int:post_id>/accept/', views.accept_post, name='accept_post'), # Mark post as accepted (POST)
    path('events/post/<int:post_id>/publish/', views.publish_post, name='publish_post'), # Trigger immediate publish (POST)
    path('events/<int:event_pk>/delete-all-posts/', views.delete_all_event_posts, name='delete_all_event_posts'), # Delete all posts for event (POST)
    path('events/generate-plan/', views.generate_event_plan, name='generate_event_plan'), # Generate plan from modal (POST)
    path('api/event/<int:event_pk>/update_details/', views.update_event_details, name='update_event_details'), # Update event details from modal (POST)


    # --- Calendar View ---
    path('calendar/', views.event_calendar, name='event_calendar'), # Month view, accepts query params for year/month/filters
    # Optional: Add year/month directly in URL if preferred: path('calendar/<int:year>/<int:month>/', ...)

    # --- Inscriptions & Public Forms ---
    path('inscriptions/', views.list_dashboard, name='list_dashboard'), # Global inscriptions list
    path('api/inscription/<int:pk>/update_status/', views.update_inscription_status, name='update_inscription_status'), # API endpoint for status update (POST)
    path('export/inscriptions/', views.export_inscriptions_pdf, name='export_inscriptions_pdf'), # PDF export
    path('export/badges/', views.export_badges_zip, name='export_badges_zip'), # Badge ZIP export

    # Public Forms (Consider moving to a separate 'public_forms' app if complexity grows)
    path('public/form/<str:form_to_show>/', views.public_forms_page, name='public_forms_page'), # Combined public form page
    path('public/form/submit/', views.handle_cta_form, name='handle_cta_form'), # Form submission handler (POST)
    path('public/form/thank-you/', views.form_thank_you, name='form_thank_you'), # Thank you page

    path('public/event/<uuid:inscription_uuid>/register/', views.event_inscription_form, name='event_inscription_form'), # Event registration form
    path('public/event/<uuid:confirmation_token>/confirm/', views.confirm_presence, name='confirm_presence'), # QR code confirmation landing page + POST handler
    path('public/event/<int:event_pk>/verify/', views.confirm_presence_by_user, name='confirm_presence_by_user'), # Manual confirmation form + POST handler

    # --- Gallery ---
    path('gallery/', views.manage_gallery, name='manage_gallery'), # View global gallery, handle single upload (POST)
    path('gallery/upload/multiple/', views.upload_gallery_images_global, name='upload_gallery_images_global'), # Handle multiple uploads (POST)
    path('gallery/delete/<int:image_id>/', views.delete_gallery_image, name='delete_gallery_image'), # Delete image (POST)
    path('api/gallery/images/', views.get_gallery_images_api, name='get_gallery_images_api'), # API to fetch gallery images for modals (GET)

    # --- OLD/DEPRECATED Post Planning (Keep if needed, otherwise remove) ---
    # re_path(r'^planning/(?:(?P<plan_id>\d+)/)?$', views.manage_post_planning, name='manage_post_planning'), # Old planning view

]
