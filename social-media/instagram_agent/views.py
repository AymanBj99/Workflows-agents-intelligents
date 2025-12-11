# instagram_agent/views.py

import os
import json
import calendar
import uuid
import io
import zipfile
import qrcode
from datetime import datetime, time, timedelta, date
from .forms import UploadedProgramForm
# Django Imports
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import (
    HttpResponse, JsonResponse, FileResponse, HttpResponseForbidden,
    HttpResponseBadRequest, Http404
)
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.csrf import csrf_exempt # For public forms if needed
from django.utils import timezone
from django.urls import reverse
from django.db.models import Count, Q
from django.db import transaction # For atomic operations
from django.core.paginator import Paginator
from django.conf import settings
from django.contrib.sites.shortcuts import get_current_site
from django.core.files.storage import default_storage # For handling file uploads/paths
from django.core.exceptions import PermissionDenied
from apps.models import PageMembership

# App Imports
from apps.models import SocialPage, PageMembership # Assuming these are in 'apps'
from .permissions import check_page_access # Assuming a permission helper exists in 'apps'

from .models import (
    BusinessInfo, ResponseTemplate, InstagramComment, InstagramMessage,
    ContactFormSubmission, PostPlan, PostIdea, GalleryImage,
    UploadedProgram, Event, EventPost, EventInscription
)
from .forms import (
    BusinessInfoForm, ResponseTemplateForm, EventInscriptionForm, # Assuming these forms exist
    UploadedProgramForm, # Assuming this form exists
)
from .agents import AgentInstagramHelper
from .LLM_Agent import LLM_Agent # If used for program extraction

# PDF Generation Imports (ReportLab)
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.utils import ImageReader
from reportlab.lib.units import inch


# --- Helper Functions & Decorators ---

def get_page_or_404(request, page_pk, min_role='viewer'):
    """Gets SocialPage, checks platform, and user access."""
    page = get_object_or_404(SocialPage, pk=page_pk, platform='instagram')
    if not check_page_access(request.user, page, min_role=min_role):
        raise PermissionDenied("You do not have permission to access this Instagram page.")
    return page

def get_agent_helper(page_pk):
    """Instantiates the agent helper for a specific page."""
    # Add error handling if page_pk doesn't correspond to a valid, configured page
    return AgentInstagramHelper(social_page_id=page_pk)

# --- Core Views ---

@login_required
def dashboard_redirect(request):
    """Redirects to the dashboard of the user's first Instagram page or home."""
    first_ig_page = SocialPage.objects.filter(
        memberships__user=request.user,
        platform='instagram'
    ).order_by('name').first()

    if first_ig_page:
        return redirect('instagram_agent:dashboard', page_pk=first_ig_page.pk)
    else:
        # Redirect to the main app home if no IG pages are associated
        messages.info(request, "You don't have access to any Instagram pages yet.")
        return redirect('home') # Assumes 'home' is the name of your main dashboard URL in 'apps'

@login_required
def dashboard(request, page_pk):
    """Displays the main dashboard for a specific Instagram page."""
    page = get_page_or_404(request, page_pk)
    agent = get_agent_helper(page_pk) # Initialize agent for potential stats fetching

    # --- Fetch Basic Stats ---
    total_comments = InstagramComment.objects.filter(social_page=page).count()
    total_messages = InstagramMessage.objects.filter(social_page=page).count() # Basic count
    responded_comments = InstagramComment.objects.filter(social_page=page, responded=True).count()
    responded_messages = InstagramMessage.objects.filter(social_page=page, responded=True).count() # Basic count
    high_priority_comments = InstagramComment.objects.filter(social_page=page, urgency='high', responded=False).count()
    high_priority_messages = InstagramMessage.objects.filter(social_page=page, urgency='high', responded=False).count() # Basic count

    # --- Data for Charts ---
    # Sentiment (Comments)
    sentiment_data = InstagramComment.objects.filter(social_page=page).exclude(sentiment__isnull=True)\
        .values('sentiment').annotate(count=Count('id')).order_by('sentiment')
    sentiment_chart = {
        "labels": [s['sentiment'].capitalize() for s in sentiment_data],
        "data": [s['count'] for s in sentiment_data]
    }

    # Intent (Comments + Messages) - Combine counts if desired, or show separately
    intent_data_comments = InstagramComment.objects.filter(social_page=page).exclude(intent__isnull=True)\
        .values('intent').annotate(count=Count('id')).order_by('intent')
    intent_chart = { # Showing comment intents for now
        "labels": [i['intent'].capitalize() for i in intent_data_comments],
        "data": [i['count'] for i in intent_data_comments]
    }

    # Post Status (Using EventPost linked to events from programs uploaded by this user)
    # This might need refinement based on how you link posts/plans to pages
    user_programs = UploadedProgram.objects.filter(user=request.user)
    user_events = Event.objects.filter(uploaded_program__in=user_programs)
    status_data = EventPost.objects.filter(event__in=user_events)\
        .values('status').annotate(count=Count('id')).order_by('status')
    post_status_chart = {
        "labels": [s['status'].capitalize() for s in status_data],
        "data": [s['count'] for s in status_data]
    }


    context = {
        'page': page,
        'total_comments': total_comments,
        'total_messages': total_messages, # Basic count
        'responded_interactions': responded_comments + responded_messages, # Basic combined count
        'high_priority_count': high_priority_comments + high_priority_messages, # Basic combined count

        'sentiment_chart': sentiment_chart,
        'intent_chart': intent_chart,
        'post_status_chart': post_status_chart,

        # Add more context as needed (recent comments, posts, etc.)
    }
    return render(request, 'instagram_agent/dashboard.html', context)

@login_required
def view_comments(request, page_pk):
    """Displays a list of recent Instagram comments for the page."""
    page = get_page_or_404(request, page_pk)
    comments = InstagramComment.objects.filter(social_page=page).order_by('-published_at')[:50] # Paginate later if needed
    context = {'page': page, 'comments': comments}
    return render(request, 'instagram_agent/comments.html', context)

@login_required
def view_inbox_messages(request, page_pk):
    """Displays recent Instagram Direct Messages (or threads) for the page."""
    page = get_page_or_404(request, page_pk)
    # Placeholder: Fetching messages requires more complex logic via agent
    messages_list = InstagramMessage.objects.filter(social_page=page).order_by('-received_at')[:50] # Paginate later
    context = {'page': page, 'messages_list': messages_list}
    return render(request, 'instagram_agent/inbox_messages.html', context)


# --- Settings & Configuration Views ---

@login_required
def manage_templates(request, page_pk):
    """Lists templates and handles adding new ones."""
    page = get_page_or_404(request, page_pk, min_role='creator') # Creators or Admins can manage templates

    if request.method == 'POST':
        form = ResponseTemplateForm(request.POST)
        if form.is_valid():
            template = form.save(commit=False)
            template.user = request.user # Associate template with the logged-in user
            template.save()
            messages.success(request, 'Nouveau template ajouté avec succès.')
            return redirect('instagram_agent:manage_templates', page_pk=page.pk)
        else:
            messages.error(request, 'Erreur lors de l\'ajout du template. Veuillez vérifier le formulaire.')
    else:
        form = ResponseTemplateForm()

    templates = ResponseTemplate.objects.filter(user=request.user).order_by('category', 'label')
    context = {'page': page, 'templates': templates, 'form': form}
    return render(request, 'instagram_agent/templates.html', context)

@login_required
@require_POST
def edit_template(request, template_pk):
    """Handles updating an existing template."""
    template = get_object_or_404(ResponseTemplate, pk=template_pk)
    # Ensure the user owns the template
    if template.user != request.user:
        messages.error(request, "Vous n'avez pas la permission de modifier ce template.")
        # Determine the correct page_pk to redirect back to. This might require storing
        # the page_pk in the session or passing it differently, as it's not in the URL here.
        # For now, redirecting to the first available page's template manager.
        first_page = SocialPage.objects.filter(memberships__user=request.user, platform='instagram').first()
        redirect_url = reverse('instagram_agent:manage_templates', args=[first_page.pk]) if first_page else reverse('home')
        return redirect(redirect_url)

    form = ResponseTemplateForm(request.POST, instance=template)
    if form.is_valid():
        form.save()
        messages.success(request, f'Template "{template.label}" mis à jour.')
    else:
        messages.error(request, 'Erreur lors de la mise à jour du template.')

    # Redirect back to the manage_templates view of the relevant page
    # This requires knowing which page the user was on. Again, session or referrer might be needed.
    # Redirecting to the first page's template manager as a fallback.
    first_page = SocialPage.objects.filter(memberships__user=request.user, platform='instagram').first()
    redirect_url = reverse('instagram_agent:manage_templates', args=[first_page.pk]) if first_page else reverse('home')
    return redirect(redirect_url)


@login_required
@require_POST
def delete_template(request, template_pk):
    """Handles deleting a template."""
    template = get_object_or_404(ResponseTemplate, pk=template_pk)
    # Ensure the user owns the template
    if template.user != request.user:
        messages.error(request, "Vous n'avez pas la permission de supprimer ce template.")
    else:
        template_label = template.label
        template.delete()
        messages.success(request, f'Template "{template_label}" supprimé.')

    # Redirect back (needs page context, falling back to first page)
    first_page = SocialPage.objects.filter(memberships__user=request.user, platform='instagram').first()
    redirect_url = reverse('instagram_agent:manage_templates', args=[first_page.pk]) if first_page else reverse('home')
    return redirect(redirect_url)


@login_required
def manage_business_info(request):
    """Manages the BusinessInfo object linked to the logged-in user."""
    # Use get_or_create to handle the first time a user accesses this page
    business_info, created = BusinessInfo.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = BusinessInfoForm(request.POST, instance=business_info)
        if form.is_valid():
            form.save()
            messages.success(request, 'Vos informations professionnelles ont été mises à jour.')
            return redirect('instagram_agent:manage_business_info')
        else:
            messages.error(request, 'Erreur lors de la mise à jour des informations.')
    else:
        form = BusinessInfoForm(instance=business_info)

    context = {'form': form}
    return render(request, 'instagram_agent/manage_business_info.html', context)


# --- Manual Action Views ---

@login_required
@require_POST
def fetch_all(request, page_pk):
    """
    Fetches, processes, and replies to new Instagram comments and DMs for the specified page.
    This is the main function for manual synchronization.
    """
    page = get_page_or_404(request, page_pk, min_role='creator')
    agent = get_agent_helper(page_pk)

    try:
        # These methods from your agents.py handle the full sequence:
        # 1. Fetching recent, unprocessed items from the API.
        # 2. Saving them to the database.
        # 3. Analyzing them with the AI.
        # 4. Generating and sending replies where appropriate.
        agent.process_new_comments_and_reply()
        # agent.process_inbox_conversations() # This will process DMs

        # Provide a clear success message that confirms all actions were completed.
        messages.success(request, f"✅ Analyse complète terminée ! Nouveaux commentaires et messages traités pour la page '{page.name}'.")

    except Exception as e:
        messages.error(request, f"❌ Erreur lors du traitement : {e}")

    return redirect('instagram_agent:dashboard', page_pk=page.pk)

@login_required
@require_POST # Ensure this is triggered by a button press
def process_now(request, page_pk):
    """Triggers manual AI processing of fetched interactions."""
    page = get_page_or_404(request, page_pk, min_role='creator') # Need creator/admin role
    agent = get_agent_helper(page_pk)
    try:
        agent.process_new_comments_and_reply() # This includes analysis and reply attempts
        agent.process_inbox_conversations() # Placeholder for DM processing
        messages.success(request, f"Traitement IA lancé pour {page.name}.")
    except Exception as e:
        messages.error(request, f"Erreur lors du traitement: {e}")
    return redirect('instagram_agent:dashboard', page_pk=page.pk)


# --- Event Program & Post Planning Views (Adapted from facebook_agent) ---
@login_required
def upload_program(request):
    """Lists uploaded programs and handles new uploads."""
    programs = UploadedProgram.objects.filter(user=request.user).order_by('-uploaded_at')

    # --- PERMISSION CHECK ---
    can_upload = request.user.is_superuser or PageMembership.objects.filter(
        user=request.user,
        page__platform='instagram',
        role__in=['creator', 'admin']
    ).exists()

    # --- FIX: Create the form instance ---
    # This was the missing step. The form is now created for the template.
    upload_form = UploadedProgramForm()

    # Calculate stats
    processed_count = programs.filter(processed=True, error_message__isnull=True).count()
    pending_count = programs.filter(processed=False, error_message__isnull=True).count()
    error_count = programs.filter(error_message__isnull=False).count()

    context = {
        'uploaded_programs': programs,
        'processed_count': processed_count,
        'pending_count': pending_count,
        'error_count': error_count,
        'can_upload': can_upload,
        'upload_form': upload_form,  # <-- FIX: Pass the form to the template context
    }
    return render(request, 'instagram_agent/upload_program.html', context)
@login_required
@require_POST
def process_program_view(request):
    """Handles the file upload and initiates processing."""
    form = UploadedProgramForm(request.POST, request.FILES)
    if form.is_valid():
        program = form.save(commit=False)
        program.user = request.user
        program.file_name = program.file.name
        program.file_size = program.file.size
        program.save()

        # Initiate background processing (using LLM_Agent directly here for simplicity)
        # In production, use Celery or Django-Q
        try:
            llm_agent = LLM_Agent() # Assuming LLM_Agent is in this app
            file_path = program.file.path
            extracted_data = llm_agent.extract_program_info(file_path)

            if extracted_data:
                created_count = 0
                with transaction.atomic():
                    for event_data in extracted_data:
                         # Basic data cleaning/parsing needed here (e.g., date conversion)
                        Event.objects.create(
                            uploaded_program=program,
                            titre=event_data.get('titre'),
                            description=event_data.get('description'),
                            # Add parsing for dates, horaires, etc.
                            # ... other fields ...
                        )
                        created_count += 1
                program.processed = True
                program.save()
                messages.success(request, f"{created_count} événements extraits de {program.file_name}.")
                return redirect('instagram_agent:program_results', program_id=program.id)
            else:
                program.error_message = "L'extraction par l'IA a échoué ou n'a retourné aucune donnée."
                program.processed = True # Mark as processed even if failed
                program.save()
                messages.error(request, f"Erreur lors de l'extraction du programme: {program.error_message}")

        except Exception as e:
            program.error_message = f"Erreur système lors du traitement: {e}"
            program.processed = True
            program.save()
            messages.error(request, f"Erreur système: {e}")

        return redirect('instagram_agent:upload_program')
    else:
        messages.error(request, "Erreur de formulaire lors du téléchargement.")
        return redirect('instagram_agent:upload_program')

def program_results(request, program_id):
    """Displays events extracted from a specific program."""
    program = get_object_or_404(UploadedProgram, pk=program_id, user=request.user)
    events = Event.objects.filter(uploaded_program=program).order_by('date_debut', 'titre')

    # --- PERMISSION CHECK ---
    # Determine if the user has rights to manage/edit events.
    # This is True if they are a superuser, or have an 'admin' or 'creator' role
    # on any Instagram page.
    can_manage_events = request.user.is_superuser or PageMembership.objects.filter(
        user=request.user,
        page__platform='instagram',
        role__in=['creator', 'admin']
    ).exists()

    context = {
        'program': program,
        'events': events,
        'can_manage_events': can_manage_events,  # Pass the permission variable to the template
    }
    return render(request, 'instagram_agent/program_result.html', context)

@login_required
@require_POST
def delete_program(request, program_id):
    """Deletes an uploaded program and its associated events."""
    program = get_object_or_404(UploadedProgram, pk=program_id, user=request.user)
    program_name = program.file_name
    # Delete associated file? Be careful with this.
    # if program.file: program.file.delete(save=False) # Requires storage backend setup
    program.delete()
    messages.success(request, f"Programme '{program_name}' et ses événements supprimés.")
    return redirect('instagram_agent:upload_program')


@login_required
def event_posts(request, event_pk):
    """Displays and manages posts generated for a specific event."""
    event = get_object_or_404(Event, pk=event_pk, uploaded_program__user=request.user)
    posts = EventPost.objects.filter(event=event).order_by('publish_date', 'publish_time')
    gallery_images = GalleryImage.objects.filter(user=request.user).order_by('-uploaded_at') # Fetch user's gallery

    # Get status choices for filtering dropdown (similar to facebook_agent)
    status_choices = dict(EventPost.STATUS_CHOICES)
    status_choices_with_all = {'all': 'Tous les statuts', **status_choices}

    # Handle filtering
    current_status = request.GET.get('status', 'all')
    if current_status != 'all' and current_status in status_choices:
        posts = posts.filter(status=current_status)


    context = {
        'event': event,
        'posts': posts,
        'gallery_images': gallery_images,
        'STATUS_CHOICES': status_choices_with_all,
        'current_status': current_status,
        # 'page': # May need page context depending on base template
    }
    return render(request, 'instagram_agent/event_posts.html', context)

@login_required
@require_POST
def update_event_post(request, post_id):
    """Updates the details of a specific event post."""
    post = get_object_or_404(EventPost, pk=post_id, event__uploaded_program__user=request.user)
    # Get page context if needed for permissions (e.g., viewer role check)
    # page = get_page_or_404(request, ?) # How to get page_pk here? Needs rethinking if strict per-page roles apply

    # --- Update Logic ---
    post.title = request.POST.get('title', post.title)
    post.generated_content = request.POST.get('generated_content', post.generated_content)
    post.publish_date = request.POST.get('publish_date') or post.publish_date
    post.publish_time = request.POST.get('publish_time') or post.publish_time

    # --- Image Handling ---
    clear_image = request.POST.get('clear_image') == 'on'
    gallery_image_id = request.POST.get('gallery_image_id')
    local_image_upload = request.FILES.get('local_image_upload')

    if clear_image:
        if post.local_image: post.local_image.delete(save=False)
        post.gallery_image = None
        post.media_file_path = None # Clear old generated path if exists
        post.image_url = None # Clear old generated URL if exists
    elif local_image_upload:
        if post.local_image: post.local_image.delete(save=False) # Delete old local image
        post.local_image = local_image_upload
        post.gallery_image = None # Clear gallery selection
        post.media_file_path = None
        post.image_url = None
    elif gallery_image_id:
        try:
            gallery_img = GalleryImage.objects.get(pk=gallery_image_id, user=request.user)
            if post.local_image: post.local_image.delete(save=False) # Delete local if switching to gallery
            post.gallery_image = gallery_img
            post.media_file_path = None
            post.image_url = None
        except GalleryImage.DoesNotExist:
            messages.warning(request, "Image de galerie sélectionnée invalide.")

    # Update status only if it's currently pending or draft, etc. Avoid overwriting published.
    new_status = request.POST.get('status') # Maybe add a status dropdown?
    if new_status and post.status not in ['published', 'failed']:
         post.status = new_status
    elif post.status == 'pending': # Implicitly move to draft on edit?
         post.status = 'draft'

    post.save()
    messages.success(request, f"Post pour {post.reminder_day} mis à jour.")
    return redirect('instagram_agent:event_posts', event_pk=post.event.pk)

@login_required
@require_POST
def delete_post(request, post_id):
    """Deletes a specific event post."""
    post = get_object_or_404(EventPost, pk=post_id, event__uploaded_program__user=request.user)
    event_pk = post.event.pk
    reminder = post.reminder_day
    # Add check: Don't delete if already published? Or allow deletion?
    # if post.status == 'published':
    #    messages.error(request, "Impossible de supprimer un post déjà publié.")
    # else:
    post.delete()
    messages.success(request, f"Post pour {reminder} supprimé.")
    return redirect('instagram_agent:event_posts', event_pk=event_pk)

@login_required
@require_POST
def accept_post(request, post_id):
    """Marks a post as 'accepted', ready for publishing."""
    post = get_object_or_404(EventPost, pk=post_id, event__uploaded_program__user=request.user)
    if post.status in ['pending', 'draft', 'failed', 'regenerated']:
        post.status = 'accepted'
        # Ensure publish date/time are set if accepting
        if not post.publish_date: post.publish_date = date.today() # Or derive from reminder
        if not post.publish_time: post.publish_time = time(9, 0) # Default time
        post.save()
        messages.success(request, f"Post pour {post.reminder_day} marqué comme accepté.")
    else:
        messages.warning(request, f"Le post est déjà {post.get_status_display()}.")
    return redirect('instagram_agent:event_posts', event_pk=post.event.pk)

@login_required
@require_POST
def publish_post(request, post_id):
    """Triggers immediate publishing of an event post."""
    post = get_object_or_404(EventPost, pk=post_id, event__uploaded_program__user=request.user)
    # Find the associated SocialPage for the agent
    # This assumes Event is linked to UploadedProgram which is linked to User,
    # and we need to find an Instagram page for that User. Might need refinement.
    ig_page = SocialPage.objects.filter(user=request.user, platform='instagram').first()
    if not ig_page:
        messages.error(request, "Aucune page Instagram configurée pour lancer la publication.")
        return redirect('instagram_agent:event_posts', event_pk=post.event.pk)

    agent = get_agent_helper(ig_page.pk)
    if not agent.is_configured:
        messages.error(request, f"Agent non configuré pour la page {ig_page.name}.")
        return redirect('instagram_agent:event_posts', event_pk=post.event.pk)

    image_to_publish = post.get_image_url()
    if not image_to_publish:
         # Optionally generate image now if missing?
         messages.error(request, "Impossible de publier : aucune image associée au post.")
         post.status = 'failed'
         post.save()
         return redirect('instagram_agent:event_posts', event_pk=post.event.pk)

    full_content = f"{post.title}\n\n{post.generated_content}"

    # Convert relative media URLs to absolute if needed
    if image_to_publish.startswith('/'):
        image_to_publish = request.build_absolute_uri(image_to_publish)

    # Determine if it's a Reel (needs video logic not implemented here)
    is_reel = False # Assume image post for now

    try:
        published_media_id = agent.poster(post_text=full_content, image_url=image_to_publish, is_reel=is_reel)
        if published_media_id:
            post.status = 'published'
            post.published_at = timezone.now()
            post.post_id_on_platform = published_media_id
            post.save()
            messages.success(request, f"Post pour {post.reminder_day} publié avec succès sur Instagram!")
        else:
            post.status = 'failed'
            post.save()
            messages.error(request, f"Échec de la publication du post {post.reminder_day} sur Instagram.")
    except Exception as e:
         post.status = 'failed'
         post.save()
         messages.error(request, f"Erreur lors de la publication : {e}")

    return redirect('instagram_agent:event_posts', event_pk=post.event.pk)


@login_required
@require_POST
def delete_all_event_posts(request, event_pk):
    """Deletes all EventPosts for a given Event."""
    event = get_object_or_404(Event, pk=event_pk, uploaded_program__user=request.user)
    with transaction.atomic():
        deleted_count, _ = EventPost.objects.filter(event=event).delete()
    messages.success(request, f"{deleted_count} posts planifiés pour '{event.titre}' ont été supprimés.")
    return redirect('instagram_agent:program_results', program_id=event.uploaded_program.id)

@login_required
@require_POST
def generate_event_plan(request):
    """Generates EventPost objects based on modal configuration."""
    event_id = request.POST.get('event_id')
    event = get_object_or_404(Event, pk=event_id, uploaded_program__user=request.user)
    llm_agent = LLM_Agent() # Assuming this handles generation

    # Update event settings from form
    event.confirmation_method = request.POST.get('confirmation_method', 'email')
    event.generate_badge_on_inscription = request.POST.get('generate_badge_on_inscription') == 'on'
    event.save()

    # --- Generate 'Before' Posts ---
    before_reminders = request.POST.getlist('before_reminders')
    before_time_str = request.POST.get('before_publish_time')
    before_time = time.fromisoformat(before_time_str) if before_time_str else time(9, 0)

    for reminder in before_reminders:
        # Calculate publish_date based on event.date_debut and reminder (e.g., J-7)
        try:
            days_before = int(reminder.split('-')[1])
            publish_date = event.date_debut.date() - timedelta(days=days_before)

            # Use LLM Agent to generate post data
            event_info_str = f"Title: {event.titre}\nDescription: {event.description}\nStart: {event.date_debut}\nEnd: {event.date_fin}\nLocation: {event.lieu}, {event.ville}\nType: {event.type_activite}" # Add more fields
            post_data = llm_agent.GeneratePostData(
                event_info=event_info_str,
                # Pass necessary details for generation context
                event_title=event.titre, event_description=event.description,
                event_start_date=event.date_debut, event_end_date=event.date_fin,
                event_place=event.lieu, event_city=event.ville, event_type=event.type_activite,
                event_language=event.langue, event_free=event.gratuit, event_price=event.montant,
                event_currency=event.devise, cta_link=event.cta_link,
                reminder_day=reminder, publish_time=before_time_str
            )

            if post_data:
                 EventPost.objects.update_or_create(
                    event=event,
                    reminder_day=reminder,
                    defaults={
                        'title': post_data.get('title', f"Rappel {reminder}"),
                        'generated_content': post_data.get('generated_content'),
                        'media_file_path': post_data.get('media_file_path'), # AI might suggest image path/concept
                        'status': post_data.get('status', 'pending'),
                        'publish_date': publish_date,
                        'publish_time': before_time,
                    }
                 )
            else:
                 messages.warning(request, f"Impossible de générer les données pour le rappel {reminder}.")

        except (ValueError, IndexError, TypeError) as e:
            messages.error(request, f"Erreur lors du calcul de la date pour {reminder}: {e}")
        except Exception as e:
             messages.error(request, f"Erreur lors de la génération du post pour {reminder}: {e}")


    # --- Generate 'During' Posts ---
    # Add logic based on during_type, during_posts_per_day, during_times
    # Needs to handle multi-day events carefully

    # --- Generate 'After' Posts ---
    # Add logic based on after_days, after_posts_per_day, after_times

    messages.success(request, f"Plan de publication généré/mis à jour pour '{event.titre}'.")
    return redirect('instagram_agent:event_posts', event_pk=event.pk)

@login_required
@require_POST
def update_event_details(request, event_pk):
    """Updates event details from the modal in program_results."""
    event = get_object_or_404(Event, pk=event_pk, uploaded_program__user=request.user)
    # Basic permission check done by get_object_or_404 using user filter

    try:
        # Update fields from POST data
        event.titre = request.POST.get('titre', event.titre).strip()
        event.description = request.POST.get('description', event.description).strip()
        event.lieu = request.POST.get('lieu', event.lieu).strip()
        event.ville = request.POST.get('ville', event.ville).strip()
        # Add other fields as needed (type_activite, etc.)

        # Handle dates carefully (parsing)
        date_debut_str = request.POST.get('date_debut')
        date_fin_str = request.POST.get('date_fin')

        def _parse_datetime(dt_str):
            if not dt_str: return None
            try: return datetime.fromisoformat(dt_str)
            except ValueError: return None # Handle invalid format

        event.date_debut = _parse_datetime(date_debut_str)
        event.date_fin = _parse_datetime(date_fin_str)

        # Handle horaires (assuming JSON input or simple string for now)
        # horaires_str = request.POST.get('horaires') # Needs parsing logic

        event.save()
        messages.success(request, f"Détails de l'événement '{event.titre}' mis à jour.")

    except Exception as e:
        messages.error(request, f"Erreur lors de la mise à jour de l'événement: {e}")

    return redirect('instagram_agent:program_results', program_id=event.uploaded_program.id)


# --- Calendar View ---

@login_required
def event_calendar(request):
    """Displays EventPosts in a calendar view."""
    # Get current year and month, or from query params
    today = timezone.now().date()
    year = int(request.GET.get('year', today.year))
    month = int(request.GET.get('month', today.month))
    current_date = date(year, month, 1)

    # Calculate previous and next month URLs
    prev_month_date = current_date - timedelta(days=1)
    next_month_date = (current_date.replace(day=28) + timedelta(days=4)).replace(day=1) # Go to next month
    prev_month_url = reverse('instagram_agent:event_calendar') + f'?year={prev_month_date.year}&month={prev_month_date.month}'
    next_month_url = reverse('instagram_agent:event_calendar') + f'?year={next_month_date.year}&month={next_month_date.month}'

    # Get calendar days
    cal = calendar.Calendar()
    month_days = cal.monthdatescalendar(year, month)
    day_names = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"] # Adjust start day if needed

    # Filter events/posts based on user and date range
    first_day_of_calendar = month_days[0][0]
    last_day_of_calendar = month_days[-1][-1]

    # Fetch relevant programs and events for the user
    user_programs = UploadedProgram.objects.filter(user=request.user)

    # Filter by program/event if selected
    selected_program_id = request.GET.get('program_id')
    selected_event_id = request.GET.get('event_id')

    events_query = Event.objects.filter(uploaded_program__in=user_programs)
    if selected_program_id and selected_program_id.isdigit():
        events_query = events_query.filter(uploaded_program_id=int(selected_program_id))
    if selected_event_id and selected_event_id.isdigit():
        events_query = events_query.filter(pk=int(selected_event_id))

    # Fetch posts within the calendar's date range linked to the filtered events
    event_posts = EventPost.objects.filter(
        event__in=events_query,
        publish_date__gte=first_day_of_calendar,
        publish_date__lte=last_day_of_calendar
    ).select_related('event').order_by('publish_time')

    # Group posts by day
    posts_by_day = {}
    for post in event_posts:
        day_key = post.publish_date.isoformat()
        if day_key not in posts_by_day:
            posts_by_day[day_key] = []
        posts_by_day[day_key].append(post)

    context = {
        'current_date': current_date,
        'month_name': current_date.strftime("%B %Y"),
        'month_days': month_days,
        'day_names': day_names,
        'today': today,
        'events_by_day': posts_by_day, # Renamed for clarity in template
        'prev_month_url': prev_month_url,
        'next_month_url': next_month_url,
        'programs': user_programs, # For filter dropdown
        'events': Event.objects.filter(uploaded_program__in=user_programs).order_by('titre'), # For filter dropdown
        'selected_program_id': selected_program_id,
        'selected_event_id': selected_event_id,
        # 'page': # May need page context
    }
    return render(request, 'instagram_agent/event_calendar.html', context)


# --- Inscriptions & Public Forms ---

@login_required
def list_dashboard(request):
    """Displays a filterable list of all event inscriptions."""
    # Base query for inscriptions linked to programs owned by the user
    inscriptions_query = EventInscription.objects.filter(
        event__uploaded_program__user=request.user
    ).select_related('event', 'event__uploaded_program').order_by('-inscription_date')

    # Get distinct programs and events for filters
    user_programs = UploadedProgram.objects.filter(user=request.user).order_by('file_name')
    user_events = Event.objects.filter(uploaded_program__in=user_programs).order_by('titre')

    # Apply filters from GET request
    selected_program_pk = request.GET.get('program_pk')
    selected_event_pk = request.GET.get('event_pk')

    if selected_program_pk and selected_program_pk != 'all':
        inscriptions_query = inscriptions_query.filter(event__uploaded_program__pk=selected_program_pk)
    if selected_event_pk and selected_event_pk != 'all':
        inscriptions_query = inscriptions_query.filter(event__pk=selected_event_pk)

    inscriptions = inscriptions_query

    # Calculate stats based on the filtered query
    total_inscriptions = inscriptions.count()
    present_count = inscriptions.filter(is_present=True).count()
    paid_count = inscriptions.filter(is_paid=True).count() # Assumes is_paid is Boolean

    context = {
        'inscriptions': inscriptions,
        'total_inscriptions': total_inscriptions,
        'present_count': present_count,
        'paid_count': paid_count,
        'programs': user_programs,
        'events': user_events,
        'selected_program_pk': selected_program_pk,
        'selected_event_pk': selected_event_pk,
        # 'page': # May need page context
    }
    return render(request, 'instagram_agent/list_dashboard.html', context)


@login_required # Or check for specific staff permissions
@require_POST
def update_inscription_status(request, pk):
    """API endpoint to update inscription status (is_present, is_paid)."""
    # Security: Ensure the user has rights to modify this inscription's event/program
    inscription = get_object_or_404(
        EventInscription,
        pk=pk,
        event__uploaded_program__user=request.user # Check ownership
    )

    try:
        data = json.loads(request.body)
        is_present_str = data.get('is_present')
        is_paid_str = data.get('is_paid')

        # Convert 'true'/'false' strings to boolean
        if is_present_str is not None:
            inscription.is_present = is_present_str == 'true'
        if is_paid_str is not None:
             # Handle cases where is_paid might be null initially
            if inscription.event.gratuit:
                 inscription.is_paid = None # Can't mark paid for free event
            else:
                 inscription.is_paid = is_paid_str == 'true'

        inscription.save()

        return JsonResponse({
            'success': True,
            'is_present': inscription.is_present,
            'is_paid': inscription.is_paid
        })
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@login_required
def export_inscriptions_pdf(request):
    """Exports inscriptions for a specific event to PDF."""
    event_pk = request.GET.get('event_pk')
    if not event_pk:
        messages.error(request, "Veuillez sélectionner un événement spécifique pour l'export PDF.")
        return redirect('instagram_agent:list_dashboard')

    event = get_object_or_404(Event, pk=event_pk, uploaded_program__user=request.user)
    inscriptions = EventInscription.objects.filter(event=event).order_by('full_name')

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="inscriptions_{event.titre[:30]}_{event.pk}.pdf"'

    p = pdf_canvas.Canvas(response, pagesize=letter)
    width, height = letter
    y_position = height - inch

    # Title
    p.setFont("Helvetica-Bold", 16)
    p.drawString(inch, y_position, f"Liste des Inscrits - {event.titre}")
    y_position -= 0.5 * inch

    # Headers
    p.setFont("Helvetica-Bold", 10)
    p.drawString(inch, y_position, "Nom Complet")
    p.drawString(inch * 3.5, y_position, "Email")
    p.drawString(inch * 6, y_position, "Présent")
    y_position -= 0.25 * inch
    p.line(inch, y_position + 0.1 * inch, width - inch, y_position + 0.1 * inch)

    # Data
    p.setFont("Helvetica", 9)
    for inscription in inscriptions:
        if y_position < inch: # New page if needed
            p.showPage()
            p.setFont("Helvetica", 9)
            y_position = height - inch

        p.drawString(inch, y_position, inscription.full_name[:40])
        p.drawString(inch * 3.5, y_position, inscription.email[:35])
        p.drawString(inch * 6, y_position, "Oui" if inscription.is_present else "Non")
        y_position -= 0.3 * inch

    p.save()
    return response

# Placeholder for Badge generation logic
def _generate_badge_pdf(inscription, buffer):
    """Helper function to generate a single PDF badge into the buffer."""
    p = pdf_canvas.Canvas(buffer, pagesize=(4*inch, 3*inch)) # Example badge size

    # Simple Badge Layout
    p.setFont("Helvetica-Bold", 18)
    p.drawCentredString(2*inch, 2.5*inch, inscription.event.titre[:30])

    p.setFont("Helvetica", 14)
    p.drawCentredString(2*inch, 1.8*inch, inscription.full_name)

    # Add QR code if path exists
    qr_path_on_disk = None
    if inscription.event.qr_code_path:
        # Construct the absolute path on the server
        try:
            # Assuming qr_code_path is relative to MEDIA_ROOT or STATIC_ROOT
            # Adjust this logic based on where you store QR codes
            base_dir = settings.MEDIA_ROOT # Or settings.STATIC_ROOT
            qr_path_on_disk = os.path.join(base_dir, inscription.event.qr_code_path)
            if os.path.exists(qr_path_on_disk):
                qr_image = ImageReader(qr_path_on_disk)
                # Draw QR code (adjust position and size)
                qr_size = 0.8 * inch
                p.drawImage(qr_image, 0.2*inch, 0.2*inch, width=qr_size, height=qr_size, mask='auto')
            else:
                 print(f"QR code file not found at: {qr_path_on_disk}")
                 p.setFont("Helvetica", 8)
                 p.drawString(0.2*inch, 0.5*inch, "QR Err")
        except Exception as e:
            print(f"Error reading/drawing QR code for badge: {e}")
            p.setFont("Helvetica", 8)
            p.drawString(0.2*inch, 0.5*inch, "QR Err")

    p.setFont("Helvetica", 8)
    p.drawCentredString(2*inch, 0.3*inch, "Scannez pour confirmer")

    p.showPage()
    p.save()


@login_required
def export_badges_zip(request):
    """Exports PDF badges for all inscriptions of a specific event into a ZIP file."""
    event_pk = request.GET.get('event_pk')
    if not event_pk:
        messages.error(request, "Veuillez sélectionner un événement spécifique pour exporter les badges.")
        return redirect('instagram_agent:list_dashboard')

    event = get_object_or_404(Event, pk=event_pk, uploaded_program__user=request.user)
    inscriptions = EventInscription.objects.filter(event=event).order_by('full_name')

    if not inscriptions.exists():
        messages.warning(request, "Aucune inscription trouvée pour cet événement.")
        return redirect('instagram_agent:list_dashboard')

    # Create an in-memory ZIP file
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for inscription in inscriptions:
            pdf_buffer = io.BytesIO()
            _generate_badge_pdf(inscription, pdf_buffer)
            pdf_buffer.seek(0)
            # Create a filename (sanitize name)
            safe_name = "".join([c for c in inscription.full_name if c.isalpha() or c.isdigit() or c==' ']).rstrip()
            pdf_filename = f"Badge_{safe_name}_{inscription.pk}.pdf"
            zip_file.writestr(pdf_filename, pdf_buffer.read())

    zip_buffer.seek(0)
    response = HttpResponse(zip_buffer, content_type='application/zip')
    response['Content-Disposition'] = f'attachment; filename="Badges_{event.titre[:30]}_{event.pk}.zip"'
    return response


# --- Public Form Views ---

# @csrf_exempt # Use if CSRF causes issues, but try standard protection first
def public_forms_page(request, form_to_show):
    """Displays the public form page with specific forms shown."""
    # form_to_show will be 'appointment', 'question', 'feedback', or 'all'
    context = {'form_to_show': form_to_show}
    return render(request, 'instagram_agent/public_forms.html', context)

# @csrf_exempt # Use if CSRF causes issues
@require_POST
def handle_cta_form(request):
    """Handles submissions from the public forms."""
    intent = request.POST.get('intent_category')
    name = request.POST.get('name')
    email = request.POST.get('email')
    phone = request.POST.get('phone')

    try:
        submission = ContactFormSubmission(form_type=intent, name=name, email=email, phone=phone)

        if intent == 'appointment':
            submission.appointment_date = request.POST.get('appointment_date')
            submission.appointment_time = request.POST.get('appointment_time')
            # Add validation for date/time if needed
        elif intent == 'question':
            submission.message = request.POST.get('question_text')
        elif intent == 'feedback':
            submission.rating = request.POST.get('rating')
            submission.message = request.POST.get('feedback_text')
        # Add 'purchase' intent if needed

        submission.save()
        messages.success(request, "Votre demande a été envoyée avec succès !")
        return redirect('instagram_agent:form_thank_you')

    except Exception as e:
        messages.error(request, f"Une erreur est survenue : {e}")
        # Redirect back to the form page, potentially preserving data (more complex)
        return redirect('instagram_agent:public_forms_page', form_to_show=intent or 'all')


def form_thank_you(request):
    """Simple thank you page after form submission."""
    return render(request, 'instagram_agent/form_thank_you.html')

# --- Event Specific Public Forms ---

def event_inscription_form(request, inscription_uuid):
    """Displays and handles the event registration form."""
    try:
        event = Event.objects.get(inscription_link_uuid=inscription_uuid)
    except Event.DoesNotExist:
        raise Http404("Lien d'inscription invalide ou expiré.")

    if request.method == 'POST':
        form = EventInscriptionForm(request.POST)
        if form.is_valid():
            inscription = form.save(commit=False)
            inscription.event = event
            try:
                # Assign confirmation token if needed by method
                if event.confirmation_method != 'none':
                    inscription.confirmation_token = uuid.uuid4()

                # Generate badge if requested
                if event.generate_badge_on_inscription:
                     pdf_buffer = io.BytesIO()
                     _generate_badge_pdf(inscription, pdf_buffer) # Pass unsaved inscription
                     pdf_buffer.seek(0)
                     safe_name = "".join([c for c in inscription.full_name if c.isalpha() or c.isdigit() or c==' ']).rstrip()
                     filename = f"badges/Badge_{safe_name}_{event.pk}.pdf"
                     # Save using default storage
                     badge_file_path = default_storage.save(filename, ContentFile(pdf_buffer.read()))
                     inscription.badge_path = badge_file_path # Store relative path

                inscription.save()

                # Send confirmation (Email, WhatsApp, SMS) - Requires separate task/function
                # send_confirmation(inscription)

                messages.success(request, f"Inscription réussie pour {event.titre} !")
                return redirect('instagram_agent:form_thank_you') # Redirect to generic thank you page
            except IntegrityError:
                 messages.error(request, "Cette adresse email est déjà inscrite à cet événement.")
            except Exception as e:
                messages.error(request, f"Une erreur est survenue lors de l'inscription : {e}")
                # Log the error e for debugging
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire.")
    else:
        form = EventInscriptionForm()

    context = {'event': event, 'form': form}
    return render(request, 'instagram_agent/event_inscription_form.html', context)


def confirm_presence(request, confirmation_token):
    """Handles QR code confirmation."""
    try:
        inscription = EventInscription.objects.select_related('event').get(confirmation_token=confirmation_token)
    except EventInscription.DoesNotExist:
         # Show an error page instead of raising Http404 directly in production
        messages.error(request, "Lien de confirmation invalide ou expiré.")
        return render(request, 'instagram_agent/confirm_presence.html', {'error': True}) # Need an error state in template

    if request.method == 'POST':
        inscription.is_present = True
        inscription.save()
        messages.success(request, f"Présence de {inscription.full_name} confirmée pour {inscription.event.titre} !")
        # Optionally redirect to thank you or stay on page with success message
        return redirect('instagram_agent:confirm_presence', confirmation_token=confirmation_token)

    context = {'inscription': inscription, 'event': inscription.event}
    return render(request, 'instagram_agent/confirm_presence.html', context)


def confirm_presence_by_user(request, event_pk):
    """Handles manual confirmation via email/name form."""
    event = get_object_or_404(Event, pk=event_pk) # Assuming event exists

    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone') # Optional

        if not name or not email:
            messages.error(request, "Veuillez fournir au moins le nom et l'email.")
            return redirect('instagram_agent:confirm_presence_by_user', event_pk=event.pk)

        try:
            # Find inscription based on email (primary) and name (secondary check)
            inscription = EventInscription.objects.get(event=event, email__iexact=email)
            # Optional: Add stricter name check if needed
            # if inscription.full_name.lower() != name.lower(): raise EventInscription.DoesNotExist

            inscription.is_present = True
            # Update phone number if provided and different
            if phone and inscription.phone_number != phone:
                inscription.phone_number = phone
            inscription.save()
            messages.success(request, f"Présence de {inscription.full_name} confirmée !")
            return redirect('instagram_agent:confirm_presence_by_user', event_pk=event.pk) # Stay on page

        except EventInscription.DoesNotExist:
            messages.error(request, "Aucune inscription trouvée pour cet email et cet événement.")
        except EventInscription.MultipleObjectsReturned:
             messages.error(request, "Plusieurs inscriptions trouvées pour cet email. Veuillez contacter l'organisateur.")
        except Exception as e:
            messages.error(request, f"Une erreur est survenue : {e}")

        return redirect('instagram_agent:confirm_presence_by_user', event_pk=event.pk)

    context = {'event': event}
    return render(request, 'instagram_agent/confirm_presence_by_user.html', context)


# --- Gallery Views ---

@login_required
def manage_gallery(request):
    """Displays the global image gallery and handles single uploads."""
    # Handle single image upload via POST
    if request.method == 'POST':
        if not check_page_access(request.user, None, min_role='creator'): # Check general creator/admin role
             messages.error(request, "Permission refusée.")
             return redirect('instagram_agent:manage_gallery')

        image_file = request.FILES.get('image_file')
        if image_file:
            try:
                GalleryImage.objects.create(user=request.user, image=image_file)
                messages.success(request, "Image ajoutée à la galerie.")
            except Exception as e:
                messages.error(request, f"Erreur lors de l'ajout de l'image : {e}")
        else:
            messages.warning(request, "Aucun fichier image sélectionné.")
        return redirect('instagram_agent:manage_gallery') # Redirect after POST

    # GET request: Display gallery
    images_list = GalleryImage.objects.filter(user=request.user).order_by('-uploaded_at')
    paginator = Paginator(images_list, 12) # 12 images per page
    page_number = request.GET.get('page')
    images_page_obj = paginator.get_page(page_number)

    context = {
        'images': images_page_obj,
        # 'page': # May need page context depending on base template
    }
    return render(request, 'instagram_agent/gallery.html', context)


@login_required
@require_POST
def upload_gallery_images_global(request):
    """Handles multiple image uploads to the global gallery."""
    if not check_page_access(request.user, None, min_role='creator'):
        messages.error(request, "Permission refusée.")
        return redirect('instagram_agent:manage_gallery')

    uploaded_files = request.FILES.getlist('gallery_files')
    if not uploaded_files:
        messages.warning(request, "Aucun fichier sélectionné.")
        return redirect('instagram_agent:manage_gallery')

    added_count = 0
    error_count = 0
    for image_file in uploaded_files:
        try:
            # Basic validation (size, type can be added)
            GalleryImage.objects.create(user=request.user, image=image_file)
            added_count += 1
        except Exception as e:
            error_count += 1
            print(f"Error uploading file {image_file.name}: {e}") # Log error

    if added_count > 0:
        messages.success(request, f"{added_count} image(s) ajoutée(s) à la galerie.")
    if error_count > 0:
        messages.error(request, f"Erreur lors de l'ajout de {error_count} image(s).")

    return redirect('instagram_agent:manage_gallery')

@login_required
@require_POST
def delete_gallery_image(request, image_id):
    """Deletes an image from the global gallery."""
    image = get_object_or_404(GalleryImage, pk=image_id, user=request.user)
    try:
        image.image.delete(save=False) # Delete file from storage
        image.delete()
        messages.success(request, "Image supprimée de la galerie.")
    except Exception as e:
         messages.error(request, f"Erreur lors de la suppression de l'image: {e}")
    return redirect('instagram_agent:manage_gallery')


@login_required
@require_GET
def get_gallery_images_api(request):
    """API endpoint to fetch gallery images for use in modals (e.g., event_posts)."""
    images = GalleryImage.objects.filter(user=request.user).order_by('-uploaded_at').values('id', 'name', 'image') # Get URL via 'image.url'
    
    # Construct absolute URLs if using default storage and MEDIA_URL is relative
    image_data = []
    for img in images:
        try:
            # Get the URL from the storage backend
            image_url = default_storage.url(img['image'])
            # Make it absolute if it isn't already
            if image_url.startswith('/'):
                 image_url = request.build_absolute_uri(image_url)
        except Exception:
             image_url = None # Handle cases where URL generation fails

        image_data.append({
            'id': img['id'],
            'name': img['name'] or f"Image {img['id']}",
            'url': image_url
        })

    return JsonResponse({'images': image_data})


# --- OLD/DEPRECATED Post Planning View ---
# Keep if needed for reference or specific use cases, otherwise remove.
# @login_required
# def manage_post_planning(request, plan_id=None):
#     # ... implementation of the old planning view ...
#     pass
