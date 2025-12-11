import calendar
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator # Utile pour la galerie
import zipfile # NOUVEAU
import requests
import re # NOUVEAU
import io
from PIL import Image, ImageDraw, ImageFont # Nouveau: Pour la génération d'images
from django.db.models import Count, Q, Sum, Case, When, IntegerField # ADD or ensure these are present
import qrcode 
from qrcode import constants
from django.contrib.sites.shortcuts import get_current_site 
from django.core.files.storage import FileSystemStorage # Required for process_program_view
from django.db import IntegrityError # Required for confirm_presence
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
# facebook_agent/views.py
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse # <--- ASSUREZ-VOUS QUE CELA EST IMPORTÉ
from django.urls import reverse
from django.db.models import Count
from django.contrib import messages
from itertools import chain
from .models import (
    FacebookComment, MessengerMessage, ResponseTemplate, ScheduledPost,
    ContactFormSubmission, PostPlan, PostIdea, BusinessInfo, GalleryImage, UploadedProgram, Event, EventPost, EventInscription
)
from .permissions import role_required, non_viewer_on_any_page_required # Make sure this is imported
from .LLM_Agent import LLM_Agent
# import page model from apps.models
from apps.models import SocialPage
from apps.models import PageMembership
from .permissions import user_has_nonviewer_membership
from .agents import AgentFacebookHelper
from datetime import datetime, time, timedelta, date
from .forms import PostPlanForm, BusinessInfoForm, EventInscriptionForm
import csv
# from datetime import date, timedelta
from django.db.models import F
from django.conf import settings # Import settings
from time import sleep
import json
import os
from dateutil import parser
from django.utils import timezone 
from django.views.decorators.http import require_POST, require_GET 
from django.contrib.auth.decorators import login_required 
from django.db import transaction 
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from .forms import UserDetailsForm
import json
from django.db.models import Count, Q
from django.views.decorators.csrf import csrf_exempt

# Instancier l'aideur de l'agent une seule fois pour la vue
# agent_helper = AgentFacebookHelper()
L=LLM_Agent()


@login_required
def dashboard(request, page_pk):
    """
    Displays the main dashboard with aggregated stats and charts for a specific page,
    ensuring the page belongs to the logged-in user.
    """
    # CRITICAL: Get the page object, ensuring it belongs to the logged-in user.
    # This prevents users from accessing each other's dashboards via the URL.
    # Ensure the user is a member of the requested page
    page = get_object_or_404(SocialPage, id=page_pk, memberships__user=request.user)

    # --- Fetch Data Scoped to the Specific Social Page ---
    print(page.pk)
    comments = FacebookComment.objects.filter(page=page)
    messages = MessengerMessage.objects.filter(page=page)
    # Note the double underscore to traverse the foreign key relationship
    posts = EventPost.objects.filter()

    # --- Calculate Key Metrics (from the filtered data) ---
    # Comments & Messages
    total_comments = comments.count()
    total_messages = messages.count()
    responded_interactions = comments.filter(responded=True).count() + messages.filter(responded=True).count()

    # Posts
    total_posts_planned = posts.count()
    posts_published = posts.filter(status='published').count()
    posts_scheduled = posts.filter(status='accepted').count()
    posts_pending = posts.filter(status='pending').count()

    # --- High Priority Items ---
    high_priority_comments = comments.filter(urgency='high').order_by('-published_at')
    high_priority_messages = messages.filter(urgency='high').order_by('-created_at')
    
    high_priority_items_list = sorted(
        chain(high_priority_comments, high_priority_messages),
        key=lambda instance: instance.published_at if isinstance(instance, FacebookComment) else instance.created_at,
        reverse=True
    )[:10]
    high_priority_count = high_priority_comments.count() + high_priority_messages.count()

    # --- Prepare Data for Charts ---
    # Sentiment data (combined)
    sentiment_stats_comments = comments.values('sentiment').annotate(count=Count('sentiment'))
    sentiment_stats_messages = messages.values('sentiment').annotate(count=Count('sentiment'))
    sentiment_data = {}
    for stat in list(sentiment_stats_comments) + list(sentiment_stats_messages):
        sentiment = stat['sentiment'] or 'unknown'
        sentiment_data[sentiment] = sentiment_data.get(sentiment, 0) + stat['count']

    # Intent data (combined)
    intent_stats_comments = comments.values('intent').annotate(count=Count('intent'))
    intent_stats_messages = messages.values('intent').annotate(count=Count('intent'))
    intent_data = {}
    for stat in list(intent_stats_comments) + list(intent_stats_messages):
        intent = stat['intent'] or 'unknown'
        intent_data[intent] = intent_data.get(intent, 0) + stat['count']
        
    # Post Status data
    post_status_data = posts.values('status').annotate(count=Count('status'))
    post_status_chart_data = {stat['status']: stat['count'] for stat in post_status_data}

    context = {
        # Pass the current page to the template for display
        'page': page,
        
        # Interaction Stats
        'total_comments': total_comments,
        'total_messages': total_messages,
        'responded_interactions': responded_interactions,
        'high_priority_count': high_priority_count,
        'high_priority_items': high_priority_items_list,
        
        # Post Stats
        'total_posts_planned': total_posts_planned,
        'posts_published': posts_published,
        'posts_scheduled': posts_scheduled,
        'posts_pending': posts_pending,
        
        # Data for JS charts
        'sentiment_labels': json.dumps(list(sentiment_data.keys())),
        'sentiment_counts': json.dumps(list(sentiment_data.values())),
        'intent_labels': json.dumps(list(intent_data.keys())),
        'intent_counts': json.dumps(list(intent_data.values())),
        'post_status_labels': json.dumps(list(post_status_chart_data.keys())),
        'post_status_counts': json.dumps(list(post_status_chart_data.values())),
    }
    return render(request, 'facebook_agent/dashboard.html', context)


@login_required
def dashboard_redirect(request):
    """Redirect the user to their default page dashboard (first page they're a member of).

    This allows the sidebar Dashboard link to work even when templates don't include a `page` variable.
    """
    # Find the first page the user is a member of
    page = SocialPage.objects.filter(memberships__user=request.user).first()
    if page:
        return redirect('dashboard', page_pk=page.pk)

    # If the user is not a member of any page, redirect them to a sensible fallback
    from django.contrib import messages
    messages.info(request, "Vous n'êtes membre d'aucune page. Veuillez ajouter ou sélectionner une page.")
    return redirect('upload_program')


@login_required
def view_comments(request, page_pk):
    """
    Displays paginated list of Facebook comments for a specific page.
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    
    # Filter comments by page - assuming you add a 'page' field to FacebookComment model
    comments = FacebookComment.objects.filter(page=page).order_by('-published_at')[:50]
    
    context = {
        'comments': comments,
        'page': page
    }
    return render(request, 'facebook_agent/comments.html', context)


@login_required
def view_inbox_messages(request, page_pk):
    """
    Displays private Messenger messages for a specific page.
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    
    # Filter messages by page
    messages_list = MessengerMessage.objects.filter(page=page).order_by('-created_at')[:50]
    
    context = {
        'messages_list': messages_list,
        'page': page
    }
    return render(request, 'facebook_agent/inbox_messages.html', context)

def cta_form(request, intent_category):
    """
    Renders a dynamic form based on a given intent category.
    """
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    context = {
        'intent_category': intent_category,
        'page': default_page
    }
    return render(request, 'facebook_agent/cta_form.html', context)


@login_required
def manage_templates(request, page_pk):
    """
    Manages response templates for a specific page.
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    
    if request.method == 'POST':
        # Block users who are only viewers
        if not user_has_nonviewer_membership(request.user):
            messages.error(request, 'Vous n\'avez pas la permission de créer des templates.')
            return redirect('manage_templates', page_pk=page_pk)
            
        category = request.POST.get('category')
        label = request.POST.get('label')
        message_template = request.POST.get('message_template')
        cta_url = request.POST.get('cta_url', '')
        
        # Create template linked to the page
        ResponseTemplate.objects.create(
            page=page,  # Link to specific page
            category=category,
            label=label,
            message_template=message_template,
            cta_url=cta_url,
            active=True
        )
        messages.success(request, 'Le template a été ajouté avec succès.')
        return redirect('manage_templates', page_pk=page_pk)
    
    # Filter templates by page
    templates = ResponseTemplate.objects.filter(page=page).order_by('category', 'label')
    
    context = {
        'templates': templates,
        'page': page
    }
    return render(request, 'facebook_agent/templates.html', context)


@login_required
def toggle_template(request, page_pk, template_id):
    """
    Activates or deactivates a response template.
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    template = get_object_or_404(ResponseTemplate, pk=template_id, page=page)
    
    template.active = not template.active
    template.save()
    
    messages.info(request, f"Le template '{template.label}' est maintenant {'actif' if template.active else 'inactif'}.")
    return redirect('manage_templates', page_pk=page_pk)


@login_required
def delete_template(request, page_pk, template_id):
    """
    Deletes a response template.
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    template = get_object_or_404(ResponseTemplate, pk=template_id, page=page)
    
    template.delete()
    messages.error(request, f"Le template '{template.label}' a été supprimé.")
    return redirect('manage_templates', page_pk=page_pk)


@login_required
def fetch_all(request, page_pk):
    # Get the specific page to ensure user has permission and to pass to the helper
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)

    # Instantiate the helper
    agent_helper = AgentFacebookHelper()

    # 1. Fetch all comments from Facebook (stores them in the database, typically as unprocessed)
    agent_helper.fetch_all_comments()

    # 2. **NEW STEP**: Analyze the newly fetched comments and generate/send replies.
    # This step executes the analysis and response logic using process_comments().
    agent_helper.process_comments()

    # Update the success message to reflect both actions
    messages.success(request, f"L'historique des commentaires pour la page '{page.name}' a été récupéré, analysé et les réponses générées.")

    # Redirect to the correct dashboard, providing the required page_pk
    return redirect('dashboard', page_pk=page_pk)

def process_now(request):
    """
    Déclenche manuellement l'analyse des nouveaux commentaires ET des messages privés.
    """
    agent_helper = AgentFacebookHelper()
    agent_helper.process_comments()
    agent_helper.process_inbox_conversations()
    
    messages.success(request, "L'analyse des commentaires et le traitement des messages non traités a été lancée.")
    return redirect('dashboard')


def manage_scheduled_posts(request):
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    if request.method == 'POST':
        post_idea = request.POST.get('post_info')
        day = request.POST.get('day')
        
        try:
            scheduled_post = ScheduledPost.objects.get(day_of_week=day)
            scheduled_post.post_idea = post_idea
            scheduled_post.status = 'scheduled'
            scheduled_post.post_text = None
            scheduled_post.published_date = None
            scheduled_post.save()
            messages.success(request, f"L'idée de post pour {scheduled_post.get_day_of_week_display()} a été mise à jour.")
        except ScheduledPost.DoesNotExist:
            new_post = ScheduledPost.objects.create(post_idea=post_idea, day_of_week=day, status='scheduled')
            messages.success(request, f"Post planifié pour {new_post.get_day_of_week_display()} ajouté.")
        
        return redirect('manage_scheduled_posts')

    all_posts = ScheduledPost.objects.all().order_by('day_of_week')
    
    context = {
        'all_posts': all_posts,
        'ScheduledPost': ScheduledPost,
        'page': default_page
    }
    
    return render(request, 'facebook_agent/posts_calendar.html', context)
    
def manage_post_planning(request, plan_id=None):
    """
    Handles the creation and management of post plans and ideas.
    Accepts an optional plan_id from the URL.
    """
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    business_info = BusinessInfo.load()
    agent = AgentFacebookHelper(language=business_info.language)

    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'create_plan':
            form = PostPlanForm(request.POST)
            if form.is_valid():
                plan = form.save()
                
                # --- AI IDEA AND IMAGE GENERATION LOGIC ---
                try:
                    # Calculate all valid dates for the plan
                    delta = plan.end_date - plan.start_date
                    all_dates = []
                    for i in range(delta.days + 1):
                        day = plan.start_date + timedelta(days=i)
                        # Exclude weekends if the option is unchecked
                        if plan.include_weekends or day.weekday() < 5: # Monday is 0, Sunday is 6
                            all_dates.append(day)

                    # Generate ideas and content for each day
                    ideas_generated_count = 0
                    for post_date in all_dates:
                        for i in range(plan.post_per_day):
                            post_number = i + 1
                            # 1. Generate idea (title) using the agent
                            idea_text = agent.generate_post_idea(
                                user_info=plan.user_info,
                                post_day=post_date.strftime("%A, %d %B %Y"),
                                post_number=post_number
                            )
                            
                            if idea_text:
                                # 2. Generate content for the idea
                                content_text = agent.generate_post_content(idea_text)
                                # 3. Create the PostIdea object with the title and content
                                PostIdea.objects.create(
                                    plan=plan,
                                    day=post_date,
                                    post_number=post_number,
                                    idea=idea_text,
                                    content=content_text,
                                    status='pending'
                                )
                                ideas_generated_count += 1
                    
                    messages.success(request, f"{ideas_generated_count} idées de posts ont été générées avec succès.")

                except Exception as e:
                    messages.error(request, f"Le plan a été créé, mais une erreur est survenue lors de la génération : {e}")
                
                return redirect('manage_post_planning', plan_id=plan.id)
            else:
                messages.error(request, "Erreur dans le formulaire. Veuillez réessayer.")
        
        elif action == 'accept_all':
            plan_id_from_post = request.POST.get('plan_id')
            publish_time_str = request.POST.get('publish_time')

            if not plan_id_from_post or not publish_time_str:
                messages.error(request, "Informations manquantes pour planifier les posts.")
                return redirect('manage_post_planning')

            try:
                publish_time = time.fromisoformat(publish_time_str)
                plan = get_object_or_404(PostPlan, id=plan_id_from_post)
                ideas_to_schedule = PostIdea.objects.filter(plan=plan)

                for idea in ideas_to_schedule:
                    idea.status = 'accepted'
                    idea.publish_time = publish_time
                    idea.save()

                messages.success(request, f"{ideas_to_schedule.count()} posts ont été acceptés et planifiés pour {publish_time_str} chaque jour.")
                return redirect('manage_post_planning', plan_id=plan_id_from_post)

            except (ValueError, PostPlan.DoesNotExist) as e:
                messages.error(request, f"Une erreur est survenue : {e}")
                return redirect('manage_post_planning')
        
        elif action == 'regenerate_all':
            plan_id_from_post = request.POST.get('plan_id')
            plan = get_object_or_404(PostPlan, id=plan_id_from_post)
            ideas = PostIdea.objects.filter(plan=plan)

            for idea in ideas:
                try:
                    new_idea_text = agent.generate_post_idea(
                        user_info=idea.plan.user_info,
                        post_day=idea.day.strftime("%A, %d %B %Y"),
                        post_number=idea.post_number,
                        previous_idea=idea.idea
                    )
                    if new_idea_text:
                        idea.idea = new_idea_text
                        idea.content = agent.generate_post_content(new_idea_text)
                        idea.status = 'pending'
                        idea.image_url = None
                        idea.save()
                except Exception as e:
                    messages.error(request, f"Erreur lors de la régénération d'une idée : {e}")
                    # Continue to the next idea, but log the error
            messages.success(request, "Toutes les idées ont été régénérées avec succès.")
            return redirect('manage_post_planning', plan_id=plan_id_from_post)

        elif action == 'delete_plan':
            plan_id_to_delete = request.POST.get('plan_id')
            plan = get_object_or_404(PostPlan, id=plan_id_to_delete)
            plan.delete()
            messages.success(request, "Le plan de posts a été supprimé avec succès.")
            # Redirect to the main planning page without a plan_id
            return redirect('manage_post_planning')
        
        elif action == 'save_changes' or request.POST.get('action'):
            print("Saving changes...")
            idea_id = request.POST.get('idea_id')
            idea = get_object_or_404(PostIdea, id=idea_id)

            # Handle different button actions
            if request.POST.get('action') == 'save_changes':
                idea.idea = request.POST.get('idea')
                idea.content = request.POST.get('content')
                idea.status = 'modified'
                
                # Handle image upload
                if 'image_file' in request.FILES:
                    uploaded_file = request.FILES['image_file']
                    # Construct file path
                    filename = f"idea_{idea.id}_{uploaded_file.name}"
                    filepath = os.path.join(settings.BASE_DIR, 'static', 'uploaded_images', filename)
                    os.makedirs(os.path.dirname(filepath), exist_ok=True)
                    # Save the new file
                    with open(filepath, 'wb+') as destination:
                        for chunk in uploaded_file.chunks():
                            destination.write(chunk)
                    # Update image URL
                    idea.image_url = os.path.join('uploaded_images', filename).replace('\\', '/')
                    messages.success(request, "L'image a été téléchargée et ajoutée au post.")
                
                # Handle gallery image selection
                elif request.POST.get('gallery_image'):
                    image_url = request.POST.get('gallery_image')
                    idea.image_url = image_url
                    messages.success(request, "L'image de la galerie a été ajoutée au post.")
                
                # If no file or gallery image, just save content changes
                else:
                    messages.success(request, "L'idée a été modifiée et enregistrée avec succès.")
                
                idea.save()
                
            elif request.POST.get('action') == 'regenerate_one':
                try:
                    new_idea_text = agent.generate_post_idea(
                        user_info=idea.plan.user_info,
                        post_day=idea.day.strftime("%A, %d %B %Y"),
                        post_number=idea.post_number,
                        previous_idea=idea.idea
                    )
                    if new_idea_text:
                        idea.idea = new_idea_text
                        idea.content = agent.generate_post_content(new_idea_text)
                        idea.status = 'modified'
                        idea.image_url = None
                        idea.save()
                        messages.success(request, "L'idée a été régénérée avec succès.")
                except Exception as e:
                    messages.error(request, f"Erreur lors de la régénération : {e}")
            
            elif request.POST.get('action') == 'generate_image':
                image_path = agent.generate_image_from_idea(idea.idea)
                if image_path:
                    idea.image_url = image_path
                    idea.save()
                    messages.success(request, "Une nouvelle image a été générée.")
                else:
                    messages.error(request, "Impossible de générer une image.")
            
            elif request.POST.get('action') == 'delete_image':
                if idea.image_url:
                    try:
                        file_path = os.path.join(settings.BASE_DIR, 'static', idea.image_url)
                        os.remove(file_path)
                    except OSError as e:
                        messages.error(request, f"Erreur lors de la suppression du fichier : {e}")
                idea.image_url = None
                idea.save()
                messages.success(request, "L'image a été supprimée.")
            
            elif request.POST.get('action') == 'suspend_one':
                idea.status = 'suspended'
                idea.save()
                messages.info(request, "Le post a été suspendu.")
            
            elif request.POST.get('action') == 'delete_one':
                plan_id_to_redirect = idea.plan.id
                idea.delete()
                messages.success(request, "L'idée de post a été supprimée.")
                return redirect('manage_post_planning', plan_id=plan_id_to_redirect)
            
            return redirect('manage_post_planning', plan_id=idea.plan.id)

    # --- Logic for GET request ---
    plans = PostPlan.objects.all().order_by('-created_at')
    current_plan = None
    ideas = []

    if plan_id:
        current_plan = get_object_or_404(PostPlan, id=plan_id)
    elif plans.exists():
        current_plan = plans.first()

    if current_plan:
        ideas = PostIdea.objects.filter(plan=current_plan).order_by('day', 'post_number')

    form = PostPlanForm()
    gallery_images = GalleryImage.objects.all().order_by('-uploaded_at')

    context = {
        'form': form,
        'plans': plans,
        'current_plan': current_plan,
        'ideas': ideas,
        'total_posts': current_plan.post_per_day if current_plan else 0,
        'total_days': (current_plan.end_date - current_plan.start_date).days + 1 if current_plan else 0,
        'gallery_images': gallery_images,
        'page': default_page
    }
    return render(request, 'facebook_agent/post_planning_modals.html', context)


# def manage_submissions(request):
#     """
#     Affiche toutes les soumissions de formulaires de contact (RDV, Question, Feedback).
#     Permet de filtrer par type de formulaire.
#     """
#     filter_type = request.GET.get('type')
#     print(filter_type)
#     submissions = ContactFormSubmission.objects.all().order_by('-submitted_at')

#     if filter_type in ['appointment', 'question', 'feedback', 'purchase']:
#         submissions = submissions.filter(form_type=filter_type)
    
#     context = {
#         'submissions': submissions,
#         'form_types': ContactFormSubmission.FORM_CHOICES, # Pour les boutons de filtre
#         'current_filter': filter_type, # Pour savoir quel bouton est actif
#     }
#     return render(request, 'facebook_agent/manage_submissions.html', context)
    
CSV_FILE_PATH = 'form_submissions.csv'
CSV_HEADER = [
    'form_type', 'submitted_at', 'name', 'email', 'phone', 
    'date', 'time', 'message', 'rating'
]

def append_to_csv(data_dict):
    """
    Cette fonction ajoute une nouvelle ligne de données au fichier CSV.
    Elle crée le fichier et son en-tête s'ils n'existent pas.
    """
    file_exists = os.path.isfile(CSV_FILE_PATH)
    try:
        # Ouvre le fichier en mode 'append' (ajout) pour ne pas écraser les données existantes
        with open(CSV_FILE_PATH, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=CSV_HEADER)
            
            if not file_exists:
                writer.writeheader()  # Écrit la ligne d'en-tête si le fichier est nouveau
            
            # Prépare la ligne à écrire en s'assurant que toutes les colonnes sont présentes
            row_to_write = {key: data_dict.get(key, '') for key in CSV_HEADER}
            writer.writerow(row_to_write)
        
        print(f"📄 Données également enregistrées dans {CSV_FILE_PATH}")
    except Exception as e:
        print(f"❌ ERREUR lors de l'écriture dans le fichier CSV : {e}")

def handle_cta_form(request):
    """
    Gère la soumission des formulaires, les enregistre dans la base de données ET dans un fichier CSV.
    """
    if request.method == 'POST':
        print("✅ Requête POST reçue sur handle_cta_form.")
        print("Données reçues:", request.POST)

        intent_category = request.POST.get('intent_category')
        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        
        # On prépare un dictionnaire avec les données communes à tous les formulaires
        data_for_csv = {
            'form_type': intent_category,
            'submitted_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'name': name,
            'email': email,
            'phone': phone,
        }

        try:
            if intent_category == 'appointment':
                appointment_date_str = request.POST.get('appointment_date')
                appointment_time_str = request.POST.get('appointment_time')
                
                if not all([appointment_date_str, appointment_time_str]):
                    messages.error(request, "La date et l'heure sont requises pour un rendez-vous.")
                    return redirect('public_forms_page', form_type='appointment')

                appointment_time = datetime.strptime(appointment_time_str, '%H:%M').time()

                if ContactFormSubmission.objects.filter(form_type='appointment', date=appointment_date_str, time=appointment_time).exists():
                    messages.error(request, "Ce créneau est déjà réservé.")
                    return redirect('form_thank_you')
                
                if ContactFormSubmission.objects.filter(form_type='appointment', email=email, date=appointment_date_str).exists():
                    messages.error(request, "Vous avez deja reserve un RDV aujourd'huit.")
                    return redirect('form_thank_you')
                # 1. Enregistrement en base de données
                submission = ContactFormSubmission.objects.create(
                    form_type='appointment', name=name, email=email, phone=phone,
                    date=appointment_date_str, time=appointment_time
                )
                print(f"🎉 Rendez-vous enregistré dans la DB (ID: {submission.id})")
                
                # 2. Mise à jour du dictionnaire et enregistrement dans le fichier CSV
                data_for_csv.update({'date': appointment_date_str, 'time': appointment_time_str})
                append_to_csv(data_for_csv)

            elif intent_category == 'question':
                question_text = request.POST.get('question_text')
                submission = ContactFormSubmission.objects.create(
                    form_type='question', name=name, email=email, phone=phone, message=question_text
                )
                print(f"🎉 Question enregistrée dans la DB (ID: {submission.id})")
                
                data_for_csv.update({'message': question_text})
                append_to_csv(data_for_csv)

            elif intent_category == 'feedback':
                feedback_text = request.POST.get('feedback_text')
                rating = request.POST.get('rating')
                submission = ContactFormSubmission.objects.create(
                    form_type='feedback', name=name, email=email, phone=phone,
                    message=feedback_text, rating=rating
                )
                print(f"🎉 Feedback enregistré dans la DB (ID: {submission.id})")
                
                data_for_csv.update({'message': feedback_text, 'rating': rating})
                append_to_csv(data_for_csv)
            
            messages.success(request, "Votre formulaire a bien été envoyé !")
            return redirect('form_thank_you')

        except Exception as e:
            print(f"❌ ERREUR lors de l'enregistrement : {e}")
            messages.error(request, f"Une erreur interne est survenue. Veuillez réessayer.")
            return redirect('public_forms_page', form_type=intent_category or 'all')

    return redirect('public_forms_all')


# NOUVELLE VUE pour la page publique des formulaires
def public_forms_page(request, form_to_show):
    """
    Affiche la page publique contenant un formulaire spécifique 
    ou tous les formulaires, en fonction du paramètre 'form_type' de l'URL.
    """
    context = {
        'form_to_show': form_to_show
    }
    return render(request, 'facebook_agent/public_forms.html', context  )

def form_thank_you(request, event_id):
    event=get_object_or_404(Event, id=event_id)
    return render(request, "facebook_agent/form_thank_you.html", {'event': event}) # <-- Corrigé

@login_required
def manage_business_info(request, page_pk):
    """
    View to manage the business information for a specific SocialPage.
    """
    # Get the specific page, ensuring the user has access
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    
    # Get or create the BusinessInfo instance for this specific page
    business_info, created = BusinessInfo.objects.get_or_create(page=page)
    
    if request.method == 'POST':
        form = BusinessInfoForm(request.POST, instance=business_info)
        if form.is_valid():
            form.save()
            messages.success(request, f"The business information for '{page.name}' has been updated successfully!")
            return redirect('manage_business_info', page_pk=page.pk)
    else:
        form = BusinessInfoForm(instance=business_info)
        
    context = {
        'form': form,
        'page': page # Pass the current page to the template
    }
    return render(request, 'facebook_agent/manage_business_info.html', context)

from django.core.files.storage import FileSystemStorage

# def manage_gallery(request):
#     images = GalleryImage.objects.all().order_by('-uploaded_at')

#     if request.method == 'POST':
#         if 'image_file' in request.FILES:
#             uploaded_file = request.FILES['image_file']
            
#             # Use FileSystemStorage to save the file to the STATIC_ROOT
#             fs = FileSystemStorage(location=os.path.join(settings.BASE_DIR, 'static', 'gallery'))
            
#             # Ensure the filename is unique to avoid overwriting
#             filename = fs.save(uploaded_file.name, uploaded_file)
            
#             # Construct the relative path to be saved in the database
#             relative_path = os.path.join('gallery', filename).replace('\\', '/')
            
#             try:
#                 # Create the GalleryImage instance with the new path
#                 GalleryImage.objects.create(image=relative_path)
#                 messages.success(request, "Image ajoutée à la galerie avec succès.")
#             except Exception as e:
#                 messages.error(request, f"Erreur lors de l'ajout de l'image : {e}")
#         else:
#             messages.error(request, "Aucun fichier n'a été sélectionné.")
#         return redirect('manage_gallery')

#     context = {
#         'images': images,
#     }
#     return render(request, 'facebook_agent/gallery.html', context)

# def delete_gallery_image(request, image_id):
#     if request.method == 'POST':
#         image_obj = get_object_or_404(GalleryImage, id=image_id)
        
#         # Construct the full path to the file in the static directory
#         file_path = os.path.join(settings.BASE_DIR, 'static', image_obj.image.name)
        
#         # Delete the file from the filesystem first
#         if os.path.exists(file_path):
#             os.remove(file_path)
        
#         # Then delete the database object
#         image_obj.delete()
#         messages.success(request, "L'image a été supprimée avec succès.")
#     return redirect('manage_gallery')

@login_required
def manage_gallery(request, page_pk):
    """
    Manages the image gallery for a specific page.
    Handles both single and multiple image uploads, and displays existing images.
    """
    # Get the page and ensure user has access
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    
    # Handle POST requests (image uploads)
    if request.method == 'POST':
        # Check if user has permission to upload (non-viewer)
        if not user_has_nonviewer_membership(request.user):
            messages.error(request, "Vous n'avez pas la permission de télécharger des images.")
            return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))
        
        # Handle multiple file upload
        if 'gallery_files' in request.FILES:
            uploaded_files = request.FILES.getlist('gallery_files')
            
            if not uploaded_files:
                messages.error(request, "Veuillez sélectionner au moins une image.")
                return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))
            
            images_saved = 0
            try:
                with transaction.atomic():
                    for file in uploaded_files:
                        GalleryImage.objects.create(
                            page=page,
                            image=file
                        )
                        images_saved += 1
                
                if images_saved > 0:
                    messages.success(request, f"{images_saved} image(s) ajoutée(s) à la galerie.")
            except Exception as e:
                messages.error(request, f"Erreur lors de l'enregistrement des images : {e}")
            
            return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))
        
        # Handle single file upload
        elif 'image_file' in request.FILES:
            uploaded_file = request.FILES['image_file']
            
            try:
                GalleryImage.objects.create(
                    page=page,
                    image=uploaded_file
                )
                messages.success(request, "Image ajoutée à la galerie avec succès.")
            except Exception as e:
                messages.error(request, f"Erreur lors de l'ajout de l'image : {e}")
            
            return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))
        
        else:
            messages.error(request, "Aucun fichier n'a été sélectionné.")
            return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))
    
    # Handle GET requests (display gallery)
    images = GalleryImage.objects.filter(page=page).order_by('-uploaded_at')
    
    # Pagination
    paginator = Paginator(images, 12)  # 12 images per page
    page_number = request.GET.get('page')
    images_page = paginator.get_page(page_number)
    
    context = {
        'images': images_page,
        'page': page
    }
    
    return render(request, "facebook_agent/gallery.html", context)
# facebook_agent/views.py

@login_required
@require_POST
def upload_gallery_images(request, page_pk):
    """
    Handles the multi-file upload for a specific page's image gallery.
    """
    # Ensure the user has permission for this page
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)

    # Block users with only 'viewer' role from uploading
    if not user_has_nonviewer_membership(request.user):
        messages.error(request, "Vous n'avez pas la permission de téléverser des images.")
        return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))

    uploaded_files = request.FILES.getlist('gallery_files')

    if not uploaded_files:
        messages.error(request, "Veuillez sélectionner au moins une image.")
        return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))

    images_saved = 0
    try:
        with transaction.atomic():
            for file in uploaded_files:
                # Create the GalleryImage and associate it with the correct page
                GalleryImage.objects.create(
                    page=page,
                    image=file
                )
                images_saved += 1

            if images_saved > 0:
                messages.success(request, f"{images_saved} image(s) ont été ajoutée(s) à la galerie.")

    except Exception as e:
        messages.error(request, f"Une erreur est survenue lors de l'enregistrement des images : {e}")

    # Redirect back to the gallery for that specific page
    return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))


@login_required
@require_POST
def delete_gallery_image(request, page_pk, image_id):
    """
    Deletes a specific image from the gallery.
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    
    # Check if user has permission to delete (non-viewer)
    if not user_has_nonviewer_membership(request.user):
        messages.error(request, "Vous n'avez pas la permission de supprimer des images.")
        return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))
    
    # Ensure the image belongs to the correct page before deleting
    image = get_object_or_404(GalleryImage, id=image_id, page=page)
    
    try:
        # Delete the image file and database record
        image.image.delete(save=False)
        image.delete()
        messages.success(request, "Image supprimée avec succès.")
    except Exception as e:
        messages.error(request, f"Erreur lors de la suppression : {e}")
    
    return redirect(reverse('manage_gallery', kwargs={'page_pk': page.pk}))


@require_GET
@login_required
def get_gallery_images_api(request, page_pk):
    """
    API endpoint to retrieve gallery images for a specific page (for AJAX calls).
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    images = GalleryImage.objects.filter(page=page).order_by('-uploaded_at')
    
    data = [{
        'id': image.id,
        'url': image.image.url,
        'uploaded_at': image.uploaded_at.strftime('%d/%m/%Y %H:%M')
    } for image in images]
    
    return JsonResponse({'images': data})
# def update_event_post(request, post_id):
#     """Mise à jour d'un EventPost, y compris le choix de l'image."""
#     post = get_object_or_404(EventPost, pk=post_id)
    
#     if request.method == 'POST':
#         # ... (Logique de mise à jour du contenu du post) ...
#         new_content = request.POST.get('content', post.generated_content)
#         post.generated_content = new_content
        
#         # LOGIQUE DE GESTION DES IMAGES (NOUVEAU)
        
#         gallery_image_id = request.POST.get('gallery_image_id')
#         local_upload_file = request.FILES.get('local_image_upload')
#         print(f"uploaded image for update_event_post : {local_upload_file}")
#         clear_image = request.POST.get('clear_image') == 'on'
        
#         if clear_image:
#             # 1. Option de retrait de l'image
#             if post.gallery_image:
#                 post.gallery_image = None
#             if post.local_image:
#                 post.local_image.delete() # Supprime l'ancien fichier local
#                 post.media_file_path.delete()
#                 post.media_file_path=None
#                 post.local_image = None
#             messages.info(request, "L'image du post a été retirée.")
#         elif gallery_image_id:
#             # 2. Option de sélection de la galerie
#             try:
#                 post.gallery_image = get_object_or_404(GalleryImage, pk=gallery_image_id)
#                 if post.local_image or post.media_file_path:
#                     post.local_image.delete() # Clear old local file
#                     post.local_image.delete() # Clear old local file
#                 post.local_image = None
#                 messages.info(request, "L'image de la galerie a été sélectionnée pour ce post.")
#             except Exception as e:
#                 messages.error(request, f"Erreur lors de la sélection de l'image de la galerie : {e}")
#         elif local_upload_file:
#             # 3. Option de téléchargement local
#             if post.local_image:
#                 post.local_image.delete() # Supprime l'ancien fichier local
#             post.local_image = local_upload_file
#             post.media_file_path = local_upload_file
#             post.gallery_image = None
#             messages.info(request, "Une nouvelle image locale a été téléchargée pour ce post.")
        
#         try:
#             post.save()
#             messages.success(request, f"Le post J-{post.reminder_day} a été mis à jour avec succès.")
#         except Exception as e:
#             messages.error(request, f"Erreur lors de la sauvegarde du post : {e}")
            
#         return redirect(reverse('event_posts', kwargs={'event_id': post.event.id})) 
        
#     # La vue GET n'est pas censée passer par ici, car elle est gérée par event_posts
#     # Mais par défaut, redirigez si une requête POST échoue.
#     return redirect(reverse('event_posts', kwargs={'event_id': post.event.id}))
@login_required
@non_viewer_on_any_page_required
def update_event_post(request, post_id):
    """Mise à jour d'un EventPost, y compris le choix de l'image."""
    post = get_object_or_404(EventPost, pk=post_id)
    
    # 🔒 PROTECTION: Empêcher la modification des posts publiés
    if post.status == 'published':
        messages.error(request, "❌ Impossible de modifier un post déjà publié sur Facebook.")
        return redirect(reverse('event_posts', kwargs={'event_id': post.event.id}))
    
    if request.method == 'POST':
        # Update text content
        new_content = request.POST.get('generated_content', post.generated_content)
        new_title = request.POST.get('title', post.title)
        post.generated_content = new_content
        post.title = new_title
        
        # Update date and time
        publish_date_str = request.POST.get('publish_date')
        publish_time_str = request.POST.get('publish_time')
        
        if publish_date_str:
            try:
                post.publish_date = datetime.strptime(publish_date_str, '%Y-%m-%d').date()
            except ValueError:
                messages.error(request, "Format de date invalide.")
        
        if publish_time_str:
            try:
                post.publish_time = datetime.strptime(publish_time_str, '%H:%M').time()
            except ValueError:
                messages.error(request, "Format d'heure invalide.")
        
        # LOGIQUE DE GESTION DES IMAGES
        gallery_image_id = request.POST.get('gallery_image_id')
        local_upload_file = request.FILES.get('local_image_upload')
        clear_image = request.POST.get('clear_image') == 'on'
            
        if gallery_image_id and gallery_image_id.strip():
            try:
                selected_gallery_image = get_object_or_404(GalleryImage, pk=gallery_image_id)
                post.gallery_image = selected_gallery_image
                post.local_image = None
                post.media_file_path = None
                messages.success(request, "L'image de la galerie a été sélectionnée pour ce post.")
            except Exception as e:
                messages.error(request, f"Erreur lors de la sélection de l'image de la galerie : {e}")
                
        elif local_upload_file:
            try:
                post.local_image = local_upload_file
                post.media_file_path = local_upload_file
                post.gallery_image = None
                messages.success(request, "Une nouvelle image locale a été téléchargée pour ce post.")
            except Exception as e:
                messages.error(request, f"Erreur lors du téléchargement de l'image : {e}")
        
        try:
            post.save()
            messages.success(request, f"Le post '{post.title}' a été mis à jour avec succès.")
        except Exception as e:
            messages.error(request, f"Erreur lors de la sauvegarde du post : {e}")
            
        return redirect(reverse('event_posts', kwargs={'event_id': post.event.id})) 
    
    # GET request fallback
    return redirect(reverse('event_posts', kwargs={'event_id': post.event.id}))


def accept_post(request, post_id):
    """Marks a single post as 'accepted' so the scheduler can pick it up."""
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    post = get_object_or_404(EventPost, id=post_id)
    
    # 🔒 PROTECTION: Empêcher la validation des posts publiés
    if post.status == 'published':
        messages.error(request, "❌ Ce post est déjà publié, impossible de le valider.")
        return redirect('event_posts', event_id=post.event_id)
    
    post.status = 'accepted'
    post.save()

    messages.success(request, f"Post '{post.title}' accepté et planifié pour publication.")
    return redirect('event_posts', event_id=post.event_id)


def delete_post(request, post_id):
    """Supprime un post EventPost."""
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    post = get_object_or_404(EventPost, id=post_id)
    
    # 🔒 PROTECTION: Empêcher la suppression des posts publiés
    if post.status == 'published':
        messages.error(request, "❌ Impossible de supprimer un post déjà publié sur Facebook.")
        return redirect('event_posts', event_id=post.event_id)
    
    event_id = post.event_id
    post.delete()
    messages.success(request, f"Post '{post.title}' supprimé avec succès.")
    return redirect('event_posts', event_id=event_id)


@login_required
@non_viewer_on_any_page_required
def publish_post(request, post_id):
    """
    Publie un post EventPost sur Facebook avec son image (galerie ou locale).
    """
    post = get_object_or_404(EventPost, id=post_id)
    
    # 🔒 PROTECTION: Empêcher la re-publication d'un post déjà publié
    if post.status == 'published':
        messages.warning(request, "⚠️ Ce post a déjà été publié sur Facebook.")
        return redirect('event_posts', event_id=post.event_id)
    
    # Préparer le contenu textuel
    title = post.title or ""
    content = post.generated_content or ""
    full_content = f"{title}\n\n{content}\n" if title else content
    
    # Déterminer le chemin de l'image à publier
    media_file_path = None
    
    # Priorité 1: Image de la galerie
    if post.gallery_image:
        try:
            media_file_path = post.gallery_image.image.path
            print(f"✅ Utilisation de l'image de galerie: {media_file_path}")
        except Exception as e:
            print(f"❌ Erreur lors de la récupération de l'image de galerie: {e}")
    
    # Priorité 2: Image locale uploadée
    elif post.local_image:
        try:
            media_file_path = post.local_image.path
            print(f"✅ Utilisation de l'image locale: {media_file_path}")
        except Exception as e:
            print(f"❌ Erreur lors de la récupération de l'image locale: {e}")
    
    # Priorité 3: Chemin média (ancien système)
    elif post.media_file_path:
        try:
            media_file_path = os.path.join(settings.BASE_DIR, 'static', post.media_file_path)
            
            if not os.path.exists(media_file_path):
                media_file_path = os.path.join(settings.MEDIA_ROOT, post.media_file_path)
                if not os.path.exists(media_file_path):
                    print(f"❌ Fichier média introuvable: {media_file_path}")
                    media_file_path = None
        except Exception as e:
            print(f"❌ Erreur lors de la récupération du média: {e}")
            media_file_path = None
    
    # Publier sur Facebook
    agent = AgentFacebookHelper()
    
    try:
        posted = agent.poster(
            post_text=full_content,
            image_url=media_file_path,
            cta_url=None
        )
        
        if posted:
            post.status = 'published'
            post.save()
            
            if media_file_path:
                messages.success(request, f"✅ Post '{post.title}' publié avec succès avec image!")
            else:
                messages.success(request, f"✅ Post '{post.title}' publié avec succès (sans image).")
        else:
            messages.error(request, f"❌ Échec de la publication du post '{post.title}'.")
    
    except Exception as e:
        print(f"❌ Erreur lors de la publication: {e}")
        messages.error(request, f"❌ Erreur lors de la publication: {str(e)}")
    
    return redirect('event_posts', event_id=post.event_id)

def upload_program_view(request):
    # Get the user's first social page to use as a default
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    
    uploaded_programs = UploadedProgram.objects.all().order_by('-uploaded_at')
    context = {
        'uploaded_programs': uploaded_programs,
        'page': default_page  # Add the default page to the context
    }
    return render(request, 'facebook_agent/upload_program.html', context)
def generate_qr_code_for_event(request, event_id, event_title):
    """
    Generate QR code for event confirmation URL
    """
    try:
        # Get the current site domain
        current_site = get_current_site(request)
        protocol = 'https' if request.is_secure() else 'http'
        
        # Build the full URL for the confirm presence page (using the new URL pattern)
        confirm_url = f"{protocol}://{current_site.domain}/facebook/event/confirm-presence/{event_id}/"

        event=get_object_or_404(Event, id=event_id)
        event.encoded_qr_code=confirm_url
        event.save()

        # Generate QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(confirm_url)
        qr.make(fit=True)
        
        # Create QR code image
        qr_img = qr.make_image(fill_color="black", back_color="white")
        
        # Create the static/images directory if it doesn't exist
        qr_dir = os.path.join(settings.BASE_DIR, 'static', 'images')
        os.makedirs(qr_dir, exist_ok=True)
        
        # Clean the event title for filename (remove special characters)
        clean_title = "".join(c for c in event_title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        clean_title = clean_title.replace(' ', '_')
        
        # Save QR code image
        qr_filename = f"qr_event_{event_id}_{clean_title}.png"
        qr_path = os.path.join(qr_dir, qr_filename)
        qr_img.save(qr_path)
        
        # Return the relative path for storing in database
        return f"images/{qr_filename}"
        
    except Exception as e:
        print(f"Error generating QR code: {e}")
        return None
@login_required
@non_viewer_on_any_page_required
def process_program_view(request):
    if request.method == 'POST' and 'program_file' in request.FILES:
        uploaded_file = request.FILES['program_file']
        file_name = uploaded_file.name
        period = request.POST.get('period')
    
        # --- Vérification d'existence ---
        if UploadedProgram.objects.filter(file_name=file_name).exists():
            messages.error(request, f"Le programme '{file_name}' existe déjà. Il n'a pas été enregistré.")
            return redirect('upload_program')
    
        # Sauvegarde du fichier temporaire (Logique existante)
        fs = FileSystemStorage(location=os.path.join(settings.BASE_DIR, 'static', 'uploads'))
        unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{file_name}"
        filename = fs.save(unique_filename, uploaded_file)
        file_path = fs.path(filename)
        
        # Création de l'instance UploadedProgram (processed=False initialement)
        program_instance = UploadedProgram.objects.create(
            user=request.user,  # <-- ADD THIS LINE            
            file_name=file_name,
            file_url=fs.url(filename),
            processed=False
        )
        
        try:
            # Extraction par l'agent LLM
            program_data = L.extract_program_info(file_path=file_path)
            
            if program_data and isinstance(program_data, list):
                events_saved_count = 0
                
                for event_data in program_data:
                    # CREATE THE EVENT FIRST
                    event = Event.objects.create(
                        uploaded_program=program_instance,
                        titre=event_data.get('titre', 'Sans titre'),
                        description=event_data.get('description'),
                        date_debut=_parse_date(event_data.get('date_debut')),
                        date_fin=_parse_date(event_data.get('date_fin')),
                        horaires=json.dumps(event_data.get('horaires', [])),
                        lieu=event_data.get('lieu'),
                        ville=event_data.get('ville'),
                        langue=event_data.get('langue'),
                        type_activite=event_data.get('type_activité'),
                        recurrent=event_data.get('recurrent', False),
                        gratuit=event_data.get('gratuit'),
                        montant=event_data.get('montant'),
                        devise=event_data.get('devise', 'MAD'),
                        periodicite=event_data.get('periodicité'),
                        status_publication=event_data.get('status_publication', 'non_validé'),
                        cta_link=event_data.get('cta_link'),
                    )
                    
                    # GENERATE QR CODE FOR THE EVENT
                    current_site = get_current_site(request)
                    domain = current_site.domain
                    relative_url = reverse('confirm_presence_by_user', kwargs={'event_id': event.id})
                    protocol = 'http' if request.is_secure() is False else 'https'
                    qr_data = f"{protocol}://{domain}{relative_url}"


                    qr_path = generate_qr_code_for_event(request, event.id, event.titre)
                    if qr_path:
                        event.qr_code_path = qr_path
                        event.save()
                    
                    events_saved_count += 1
    
                # Mise à jour de l'état du programme après succès
                program_instance.processed = True
                program_instance.save()
    
                messages.success(request, f"Le programme a été traité et {events_saved_count} événements ont été enregistrés avec leurs QR codes.")
                
                return redirect('program_results', program_id=program_instance.id)
            else:
                program_instance.error_message = "Aucune donnée n'a pu être extraite ou le format est invalide."
                program_instance.save()
                messages.error(request, "Aucune donnée n'a pu être extraite du programme.")
                return redirect('upload_program')
            
        except Exception as e:
            program_instance.error_message = str(e)
            program_instance.save()
            messages.error(request, f"Une erreur est survenue lors du traitement du programme: {e}")
            return redirect('upload_program')
            
        finally:
            if os.path.exists(file_path):
                fs.delete(filename)
    
    messages.error(request, "Requête non valide.")
    return redirect('upload_program')


def confirm_presence_by_user(request, event_id):
    
    event=get_object_or_404(Event, id=event_id)
    context = {'event': event}

    if request.method == "POST":
        full_name = request.POST.get('name')
        email = request.POST.get('email')
        phone_number = request.POST.get('phone')

        if not all([full_name]):
            messages.error(request, "Veuillez remplir le champ Nom Complet.")
            return render(request, 'facebook_agent/confirm_presence_by_user.html', context)

        try:
            # 1. Search for an existing inscription using event and email (most reliable)
            # Use __iexact for case-insensitive name comparison
            inscription = EventInscription.objects.get(
                event=event,
                email=email,
                full_name=full_name 
            )
            
            # 2. Check if already confirmed
            if inscription.present:
                messages.info(request, "Votre présence est déjà confirmée.")
                # Redirect to the badge success page to display the badge
                return render(request, 'facebook_agent/confirm_presence_by_user.html')
            
            # 3. Update the inscription record
            if phone_number:
                 inscription.phone_number = phone_number
            
            inscription.present = True # The critical update
            inscription.save()
            
            # 4. Success: Redirect to the success page to display the badge
            messages.success(request, f"Votre présence pour l'événement '{event.titre}' a été confirmée avec succès!")
            return render(request, 'facebook_agent/confirm_presence_by_user.html')

        except EventInscription.DoesNotExist:
            messages.error(request, "Aucune inscription trouvée avec ces informations pour cet événement. Veuillez vérifier votre nom et votre email.")
            return render(request, 'facebook_agent/confirm_presence_by_user.html')
        except Exception as e:
            messages.error(request, f"Une erreur inattendue s'est produite lors de la confirmation: {e}")
            return render(request, 'facebook_agent/confirm_presence_by_user.html')

    # For GET request or POST failure
    return render(request, 'facebook_agent/confirm_presence_by_user.html', context)


def confirm_presence_for_event(request, inscription_id):
    """
    Confirms presence for an existing EventInscription by setting present=True.
    Redirects to the badge success page upon success.
    """
    # 1. Fetch the existing inscription
    inscription = get_object_or_404(EventInscription, id=inscription_id)
    event = inscription.event 
    
    # Context to be used for initial GET or re-rendering form on error
    context = {'inscription': inscription, 'event': event}

    # If already confirmed, redirect immediately
    if inscription.present:
        messages.info(request, "Votre présence est déjà confirmée. Voici votre badge.")
        return redirect('event_inscription_success', inscription_id=inscription.id)

    if request.method == 'POST':
        # 2. Retrieve form data for verification/update
        full_name = request.POST.get('name') 
        email = request.POST.get('email')
        phone_number = request.POST.get('phone') 
        
        # Basic validation (Ensure required fields are present)
        if not all([full_name, email]):
            messages.error(request, "Veuillez remplir les champs Nom Complet et Email.")
            return render(request, 'facebook_agent/confirm_presence.html', context)
        
        try:
            # 3. Update the existing inscription record
            inscription.full_name = full_name
            inscription.email = email
            inscription.phone_number = phone_number
            inscription.present = True # The critical update
            inscription.save()
            
            # 4. Success: Redirect to the success page to display the badge
            messages.success(request, f"Présence a été confirmée avec succès!")
            return render(request, 'facebook_agent/confirm_presence.html', context)

        except Exception as e:
            messages.error(request, f"Une erreur inattendue s'est produite lors de la confirmation: {e}")
            return render(request, 'facebook_agent/confirm_presence.html', context)

    # 5. GET request: Render the form
    return render(request, 'facebook_agent/confirm_presence.html', context)

def program_results(request, program_id):
    """
    Affiche la liste détaillée des événements et prépare les données pour les modales,
    y compris les QR codes pour l'inscription et la confirmation.
    """
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    program = get_object_or_404(UploadedProgram, pk=program_id)
    events = Event.objects.filter(uploaded_program=program).order_by('date_debut')

    for event in events:
        # Generate and attach inscription link and QR code
        inscription_link = request.build_absolute_uri(reverse('event_inscription_form', kwargs={'event_id': event.id}))
        inscription_qr_path = _generate_qr_code(request, inscription_link, f"inscription_{event.titre}", event.id)
        
        # Attach to the event object for template access
        event.inscription_link_url = inscription_link
        event.inscription_qr_code_path = inscription_qr_path

        # Generate and attach confirmation link and QR code (if not already done)
        if not event.encoded_qr_code or not event.qr_code_path:
            confirm_link = request.build_absolute_uri(reverse('confirm_presence_by_user', kwargs={'event_id': event.id}))
            confirm_qr_path = _generate_qr_code(request, confirm_link, f"confirm_{event.titre}", event.id)
            event.encoded_qr_code = confirm_link
            event.qr_code_path = confirm_qr_path
            event.save()

    context = {
        'program': program,
        'events': events,
        'page': default_page
    }
    return render(request, 'facebook_agent/program_result.html', context)

# 3. Nouvelle vue pour la suppression d'un programme
@login_required
@non_viewer_on_any_page_required
def delete_program_view(request, program_id):
    # Récupère le programme ou renvoie une 404
    program = get_object_or_404(UploadedProgram, pk=program_id)
    file_name = program.file_name 
    
    # La suppression de UploadedProgram supprime automatiquement tous les Events liés
    program.delete()
    
    messages.success(request, f"Le programme '{file_name}' et ses événements associés ont été supprimés.")
    return redirect('upload_program')
     
# def _parse_date(date_string):
#     if not date_string:
#         return None
#     try:
#         # dateutil.parser est plus tolérant aux différents formats générés par l'IA
#         return parser.parse(date_string)
#     except Exception:
#         return None
    

def _parse_date(date_str):
    """
    Helper function to parse date strings using dateutil parser.
    """
    if date_str:
        try:
            # Use dateutil.parser to handle various formats
            dt = parser.parse(date_str)
            # Make the datetime timezone aware if it is not
            if timezone.is_aware(dt):
                return dt
            else:
                return timezone.make_aware(dt)
        except Exception as e:
            print(f"Error parsing date '{date_str}': {e}")
            return None
    return None

@login_required
@non_viewer_on_any_page_required
def generate_event_plan(request):
    """
    Gère la planification des posts d'un événement, y compris la sauvegarde
    des options de configuration comme la méthode de confirmation et la génération de badges.
    Prend en charge les posts avant, pendant et après l'événement.
    """
    if request.method == 'POST':
        event_id = request.POST.get('event_id')
        event = get_object_or_404(Event, id=event_id)
        
        # --- 1. Sauvegarder les options de configuration de la modale ---
        event.confirmation_method = request.POST.get('confirmation_method', 'email')
        event.generate_badge_on_inscription = request.POST.get('generate_badge_on_inscription') == 'on'
        
        # --- 2. Préparer les informations pour l'agent IA ---
        L = LLM_Agent() # Instancier votre agent IA
        inscription_link = request.build_absolute_uri(
            reverse('event_inscription_form', kwargs={'event_id': event.id})
        )
        
        event_info = f"""
        Title: {event.titre}
        Description: {event.description or "No description available."}
        Start Date: {event.date_debut}
        End Date: {event.date_fin}
        Place: {event.lieu or ""}
        City: {event.ville or ""}
        Type: {event.type_activite or ""}
        Language: {event.langue or "fr"}
        Free: {"Yes" if event.gratuit else "No"}
        Price: {event.montant or ""}
        Currency: {event.devise or ""}
        CTA Link: {inscription_link}
        reminder: 
        """
        
        created_posts = []
        
        # --- 3. Gérer les posts AVANT l'événement (J-X) ---
        before_reminders = request.POST.getlist('before_reminders')
        before_publish_time = request.POST.get('before_publish_time', '09:00')
        
        for reminder in before_reminders:
            try:
                ai_response = L.GeneratePostData(event_info + f' Pre-event reminder {reminder}')
                
                publish_date = None
                if event.date_debut and reminder.startswith("J-"):
                    days_before = int(reminder.replace("J-", ""))
                    event_date = event.date_debut.date() if hasattr(event.date_debut, 'date') else event.date_debut
                    publish_date = event_date - timedelta(days=days_before)
                
                post, created = EventPost.objects.update_or_create(
                    event=event,
                    reminder_day=reminder,
                    defaults={
                        "title": ai_response.get("title", f"Rappel {reminder} - {event.titre}"),
                        "generated_content": ai_response.get("generated_content", ""),
                        "media_file_path": ai_response.get("media_file_path", ""),
                        "publish_time": before_publish_time,
                        "publish_date": publish_date,
                        "status": "draft",
                    }
                )
                
                created_posts.append({ "id": post.id, "reminder": reminder, "phase": "before", "created": created })
                
            except Exception as e:
                print(f"⚠️ Erreur lors de la génération du post AVANT l'événement pour {reminder}: {e}")
        
        # --- 4. Gérer les posts PENDANT l'événement (pour les événements de plusieurs jours) ---
        # Allow during posts generation even for single-day events.
        # Previously code only ran for multi-day events (start != end).
        # Change to run whenever date_debut and date_fin are present and user requested >0 posts.
        # If event has a start date, allow generation. If end date is missing, treat it as single-day event.
        if event.date_debut:
            during_type = request.POST.get('during_type', 'everyday')
            # Safer integer parsing
            try:
                during_posts_per_day = int(request.POST.get('during_posts_per_day', 0) or 0)
            except (ValueError, TypeError):
                during_posts_per_day = 0

            # Support names with and without [] (some browsers/clients differ)
            during_times = request.POST.getlist('during_times[]') or request.POST.getlist('during_times') or []

            # Debug info to trace why during posts may not be created
            print(f"[generate_event_plan] during_type={during_type}, during_posts_per_day={during_posts_per_day}, during_times={during_times}")

            # If user explicitly chose 'none', skip creating any during posts
            if during_type == 'none':
                print("[generate_event_plan] during_type is 'none' -> skipping during posts generation")
            else:
                # Only proceed if the user requested at least one post per day
                if during_posts_per_day > 0:
                    start_day = event.date_debut.date() if hasattr(event.date_debut, 'date') else event.date_debut
                    if event.date_fin:
                        end_day = event.date_fin.date() if hasattr(event.date_fin, 'date') else event.date_fin
                    else:
                        end_day = start_day

                    # Add debug information for dates
                    print(f"[generate_event_plan] Event dates: start={start_day}, end={end_day}")
                    
                    delta = end_day - start_day
                    event_days = [start_day + timedelta(days=i) for i in range(delta.days + 1)]
                    print(f"[generate_event_plan] Total days in event: {len(event_days)}, days list: {event_days}")

                    # Handle post creation based on during_type
                    print(f"[generate_event_plan] during_type: {during_type}, event_days: {event_days}")
                    if during_type == 'first_last':
                        # Process first day and last day
                        days_to_process = [(1, event_days[0], "Premier")]
                        if len(event_days) > 1:
                            # For multi-day events, add last day with its actual day number
                            last_day_num = len(event_days)
                            days_to_process.append((last_day_num, event_days[-1], "Dernier"))
                            print(f"[generate_event_plan] Adding last day: day {last_day_num}, date {event_days[-1]}")
                    elif during_type == 'first_only':
                        days_to_process = [(1, event_days[0], "Premier")]
                    else:  # 'none' or any other value
                        print("[generate_event_plan] No during posts requested")
                        days_to_process = []
                    
                    print(f"[generate_event_plan] Days to process: {days_to_process}")

                    # Create posts for each selected day
                    for day_num, post_day, day_type in days_to_process:
                        print(f"[generate_event_plan] Creating posts for {day_type} jour (day {day_num})")
                        print(f"[generate_event_plan] Post date: {post_day}, Times: {during_times}")
                        
                        for post_num in range(during_posts_per_day):
                            try:
                                post_time = during_times[post_num] if post_num < len(during_times) else "12:00"
                                reminder_key = f"DURING-D{day_num}-P{post_num+1}"
                                day_label = f"{day_type} jour" if day_type in ["Premier", "Dernier"] else f"Jour {day_num}"

                                print(f"[generate_event_plan] Creating post with reminder_key={reminder_key}, day_label={day_label}")

                                ai_response = L.GeneratePostData(
                                    event_info + f"During event post - {day_label}, Post {post_num+1}"
                                )

                                post, created = EventPost.objects.update_or_create(
                                    event=event,
                                    reminder_day=reminder_key,
                                    defaults={
                                        "title": ai_response.get("title", f"En cours - {day_label} - {event.titre}"),
                                        "generated_content": ai_response.get("generated_content", ""),
                                        "media_file_path": ai_response.get("media_file_path", ""),
                                        "publish_time": post_time,
                                        "publish_date": post_day,
                                        "status": "draft",
                                    }
                                )
                                created_posts.append({ "id": post.id, "reminder": reminder_key, "phase": "during", "created": created })
                            except Exception as e:
                                print(f"⚠️ Erreur lors de la génération du post PENDANT l'événement: {e}")
                    # Debug summary for during posts
                    try:
                        during_created = [p for p in created_posts if p.get('phase') == 'during']
                        print(f"[generate_event_plan] During posts summary: days_to_process={days_to_process}, created_count={len(during_created)}, details={during_created}")
                    except Exception as e:
                        print(f"[generate_event_plan] Could not print during posts summary: {e}")
        
        # --- 5. Gérer les posts APRÈS l'événement ---
        after_days = int(request.POST.get('after_days', 3))
        after_posts_per_day = int(request.POST.get('after_posts_per_day', 2))
        after_times = request.POST.getlist('after_times[]')
        
        end_date_ref_raw = event.date_fin if event.date_fin else event.date_debut
        end_date_ref = None
        if end_date_ref_raw:
            end_date_ref = end_date_ref_raw.date() if hasattr(end_date_ref_raw, 'date') else end_date_ref_raw
        
        if end_date_ref:
            for day_offset in range(1, after_days + 1):
                post_date = end_date_ref + timedelta(days=day_offset)
                
                for post_num in range(after_posts_per_day):
                    try:
                        post_time = after_times[post_num] if post_num < len(after_times) else "14:00"
                        reminder_key = f"AFTER-J+{day_offset}-P{post_num+1}"
                        
                        ai_response = L.GeneratePostData(
                            event_info + f" Post-event content - Day {day_offset} after, Post {post_num+1}"
                        )
                        
                        post, created = EventPost.objects.update_or_create(
                            event=event,
                            reminder_day=reminder_key,
                            defaults={
                                "title": ai_response.get("title", f"Après l'événement J+{day_offset} - {event.titre}"),
                                "generated_content": ai_response.get("generated_content", ""),
                                "media_file_path": ai_response.get("media_file_path", ""),
                                "publish_time": post_time,
                                "publish_date": post_date,
                                "status": "draft",
                            }
                        )
                        created_posts.append({ "id": post.id, "reminder": reminder_key, "phase": "after", "created": created })
                    except Exception as e:
                        print(f"⚠️ Erreur lors de la génération du post APRÈS l'événement: {e}")
        
        # --- 6. Finaliser et sauvegarder le statut de l'événement ---
        event.configured = True
        config_data = {
            'before_reminders': before_reminders,
            'before_publish_time': before_publish_time,
            'during_type': request.POST.get('during_type'),
            'during_posts_per_day': int(request.POST.get('during_posts_per_day', 0)),
            'during_times': request.POST.getlist('during_times[]'),
            'after_days': after_days,
            'after_posts_per_day': after_posts_per_day,
            'after_times': request.POST.getlist('after_times[]'),
            'confirmation_method': event.confirmation_method,
            'generate_badge': event.generate_badge_on_inscription,
        }
        event.publication_reminders = json.dumps(config_data)
        event.save()
        
        # --- 7. Message de succès et redirection ---
        total_created = len([p for p in created_posts if p['created']])
        total_updated = len([p for p in created_posts if not p['created']])
        messages.success(
            request, 
            f"✅ Plan de publication généré : {total_created} nouveau(x) post(s), {total_updated} mis à jour."
        )
        
        return redirect('event_posts', event_id=event.id)
    
    # Rediriger si la requête n'est pas de type POST
    return redirect('upload_program')


# def generate_event_plan(request):
    if request.method == 'POST':
        event_id = request.POST.get('event_id')
        publish_time = request.POST.get('publish_time')
        reminders = request.POST.getlist('reminders')  # liste des J-X sélectionnés
        print(reminders)
        event=get_object_or_404(Event, id=event_id)
        inscription_link = request.build_absolute_uri(
            reverse('event_inscription_form', kwargs={'event_id': event.id})
        )
        print(f"Generated Inscription Link: {inscription_link}")
        event_info = f"""
        Title: {event.titre}
        Description: {event.description or "No description available."}
        Start Date: {event.date_debut}
        End Date: {event.date_fin}
        Place: {event.lieu or ""}
        City: {event.ville or ""}
        Type: {event.type_activite or ""}
        Language: {event.langue or "English"}
        Free: {"Yes" if event.gratuit else "No"}
        Price: {event.montant or ""}
        Currency: {event.devise or ""}
        CTA Link: {inscription_link}
        Reminders : {reminders}
        """
        created_posts = []

        # Loop through each selected reminder (J-X)
        for reminder in reminders:
            print(reminder)
            try:
                # --- Generate AI content ---
                ai_response = L.GeneratePostData(event_info)
                print(f"\n🔹 AI response for {reminder}:\n", json.dumps(ai_response, indent=2))

                # --- Calculate publish_date based on event start date and reminder (J-X) ---
                publish_date = None
                if event.date_debut and reminder.startswith("J-"):
                    try:
                        days_before = int(reminder.replace("J-", ""))
                        publish_date = event.date_debut - timedelta(days=days_before)
                    except ValueError:
                        print("Invalid J-X value; keep publish_date None")
                         
                # --- Create or update the EventPost ---
                post, created = EventPost.objects.update_or_create(
                    event=event,
                    reminder_day=reminder,
                    defaults={
                        "title": ai_response.get("title", "Untitled Post"),
                        "generated_content": ai_response.get("generated_content", ""),
                        "media_file_path": ai_response.get("media_file_path", ""),
                        "publish_time": publish_time,
                        "publish_date": publish_date,
                        "status": ai_response.get("status", "pending"),
                    }
                )

                created_posts.append({
                    "id": post.id,
                    "reminder": reminder,
                    "created": created
                })

            except Exception as e:
                print(f"⚠️ Error generating or saving post for {reminder}: {e}")

        print(f"\n✅ Successfully generated {len(created_posts)} posts for event '{event.titre}'\n")
        event.configured=True
        event.publication_reminders=json.dumps(reminders)
        event.save()
        return redirect('event_posts', event_id)

    # return render
@login_required
def event_posts(request, event_id):
    """
    Affiche la liste des posts planifiés pour un événement spécifique, avec filtres.
    """
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    event = get_object_or_404(Event, pk=event_id)
    posts = EventPost.objects.filter(event=event).order_by('publish_date', 'publish_time')

    # Récupération des paramètres de filtre
    filter_status = request.GET.get('status')
    filter_phase = request.GET.get('phase') 

    # Application des filtres
    if filter_status and filter_status != 'all':
        posts = posts.filter(status=filter_status)
    
    if filter_phase and filter_phase != 'all':
        posts = posts.filter(phase=filter_phase)

    # ======================== FIXED: Fetch gallery images for the page ========================
    # Get gallery images that belong to the default page (or the page associated with the event)
    # Since GalleryImage has a 'page' field, not 'program', we filter by page
    if default_page:
        gallery_images = GalleryImage.objects.filter(page=default_page).order_by('-uploaded_at')
    else:
        # If no default page, show no images (or you could show all images with page=None)
        gallery_images = GalleryImage.objects.none()
    # ========================================================================================

    context = {
        'event': event,
        'posts': posts,
        'event_id': event_id,
        'gallery_images': gallery_images,
        'current_status': filter_status or 'all',
        'current_phase': filter_phase or 'all',
        'page': default_page,
        # Définition des choix pour les filtres dans le contexte
        'STATUS_CHOICES': [
            ('all', 'Tous les statuts'),
            ('pending', 'En attente'), 
            ('accepted', 'Accepté/Planifié'), 
            ('published', 'Publié'), 
            ('suspended', 'Suspendu')
        ],
        'PHASE_CHOICES': [
            ('all', 'Toutes les phases'),
            ('before', 'Avant événement'),
            ('during', 'Pendant événement'),
            ('after', 'Après événement')
        ]
    }
    
    return render(request, 'facebook_agent/event_posts.html', context)


def event_inscription_form(request, event_id):
    """
    Displays the event inscription form, pre-filled with event data,
    and handles form submission, including duplicate checks and conditional redirection.
    """
    event = get_object_or_404(Event, id=event_id)
    context = {'event': event}

    if request.method == 'POST':
        form = EventInscriptionForm(request.POST)
        
        if form.is_valid():
            full_name = form.cleaned_data.get('full_name')
            email = form.cleaned_data.get('email')

            duplicate_check = EventInscription.objects.filter(
                event=event
            ).filter(
                Q(email__iexact=email) | Q(full_name__iexact=full_name) 
            )
            
            if duplicate_check.exists():
                messages.warning(request, "Vous êtes déjà inscrit(e) à cet événement. Une inscription avec ce nom ou cet email existe déjà.")
                context['form'] = form
                return render(request, "facebook_agent/event_inscription_form.html", context)

            try:
                inscription = form.save(commit=False)
                inscription.event = event
                inscription.save()
                
                # ⬇️⬇️⬇️ NOUVELLE LOGIQUE DE REDIRECTION CONDITIONNELLE ⬇️⬇️⬇️
                # Vérifier si l'option de génération de badge est activée pour cet événement
                if event.generate_badge_on_inscription:
                    # Si OUI, rediriger vers la page qui affiche le badge
                    return redirect('event_inscription_success', inscription_id=inscription.id)
                else:
                    # Si NON, rediriger vers la simple page de remerciement
                    return redirect('form_thank_you')
                # ⬆️⬆️⬆️ FIN DE LA NOUVELLE LOGIQUE ⬆️⬆️⬆️

            except Exception as e:
                messages.error(request, f"Une erreur inattendue s'est produite lors de l'enregistrement: {e}")
                context['form'] = form
                return render(request, "facebook_agent/event_inscription_form.html", context)
        
        else:
            messages.error(request, "Erreur dans le formulaire. Veuillez vérifier les informations et réessayer.")
            context['form'] = form
    else:
        form = EventInscriptionForm(initial={'event_id': event_id})
        context['form'] = form

    return render(request, "facebook_agent/event_inscription_form.html", context)

def event_inscription_success(request, inscription_id):
    """
    Affiche la page de remerciement après l'inscription.
    """
    # Récupère l'inscription avec les détails de l'événement associé
    inscription = get_object_or_404(EventInscription.objects.select_related('event'), id=inscription_id)
    context = {
        'inscription': inscription,
        'event': inscription.event,
    }
    # Assurez-vous que cette vue est appelée par la fonction de traitement du formulaire 
    # (non montrée, mais elle devrait exister) après la sauvegarde.
    return render(request, 'facebook_agent/inscription_thanks.html', context) # <-- Corrigé

def inscrits(request):
    if request.method=="POST":
        pass

    context = {}

    return render(request, "facebook_agent/inscrits.html", context)

@require_POST
def regenerate_post(request, post_id):
    """Handles the regeneration of a single EventPost using the LLM."""
    post = get_object_or_404(EventPost, id=post_id)

    # 1. Prepare data for the LLM
    event_info = str(post.event) # Assuming Event.__str__ is descriptive
    post_details = json.dumps({
        'reminder_day': post.reminder_day,
        'publish_time': str(post.publish_time),
    })
    
    # Optional: Get user feedback from the request body if you add an input field
    # additional_instructions = request.POST.get('instructions', None)

    # 2. Call the LLM Agent
    try:
        ai_response = L.RegeneratePostData(event_info, post_details)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': f"Erreur LLM: {e}"}, status=500)

    if ai_response:
        # 3. Update the existing post object
        post.title = ai_response.get("title", f"Regenerated Post ({post.reminder_day})")
        post.generated_content = ai_response.get("generated_content", "")
        # post.media_file_path = ai_response.get("media_file_path", post.media_file_path) # Optionally regenerate image path
        post.status = 'draft' # Reset to draft for review
        post.save()
        
        return JsonResponse({
            'status': 'success',
            'message': "Post regénéré avec succès. Veuillez le vérifier.",
            'new_content': post.generated_content,
            'new_title': post.title,
            'new_status': post.status
        })
    
    return JsonResponse({'status': 'error', 'message': "Échec de la regénération (format IA invalide)."}, status=400)

def modify_post(request, post_id):
    post=get_object_or_404(EventPost, id=post_id)
    if post:
        post.title=request.POST.get['title']
        post.generated_content=request.POST.get['']

    return 0

def accept_post(request, post_id):
    """Marks a single post as 'accepted' so the scheduler can pick it up."""
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    post = get_object_or_404(EventPost, id=post_id)
    print(post)
    # The crucial status update for the scheduler
    post.status = 'accepted'
    post.save()

    messages.success(request, f"Post '{post.title}' accepté et planifié pour publication.")
    posts=EventPost.objects.filter(event_id=post.event_id)
    event=get_object_or_404(Event, id=post.event_id)
    context={
        'posts':posts,
        'event':event,
        'event_id': post.event_id,
        'page': default_page
    }
    return render(request, "facebook_agent/event_posts.html", context)

def delete_post(request, post_id):
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    post=get_object_or_404(EventPost, id=post_id)
    post.delete()
    messages.success(request, f"Post '{post.title}' supprimé avec succé.")
    posts=EventPost.objects.filter(event_id=post.event_id)
    event=get_object_or_404(Event, id=post.event_id)
    context={
        'posts':posts,
        'event':event,
        'event_id': post.event_id,
        'page': default_page
    }
    return render(request, "facebook_agent/event_posts.html", context)

@login_required
@non_viewer_on_any_page_required
def publish_post(request, post_id):
    """
    Publie un post EventPost sur Facebook avec son image (galerie ou locale).
    """
    post = get_object_or_404(EventPost, id=post_id)
    
    # Préparer le contenu textuel
    title = post.title or ""
    content = post.generated_content or ""
    full_content = f"{title}\n\n{content}\n" if title else content
    
    # Déterminer le chemin de l'image à publier
    media_file_path = None
    
    # Priorité 1: Image de la galerie
    if post.gallery_image:
        try:
            # Utiliser le chemin absolu du fichier image de la galerie
            media_file_path = post.gallery_image.image.path
            print(f"✅ Utilisation de l'image de galerie: {media_file_path}")
        except Exception as e:
            print(f"❌ Erreur lors de la récupération de l'image de galerie: {e}")
    
    # Priorité 2: Image locale uploadée
    elif post.local_image:
        try:
            # Utiliser le chemin absolu du fichier image locale
            media_file_path = post.local_image.path
            print(f"✅ Utilisation de l'image locale: {media_file_path}")
        except Exception as e:
            print(f"❌ Erreur lors de la récupération de l'image locale: {e}")
    
    # Priorité 3: Chemin média (ancien système)
    elif post.media_file_path:
        try:
            # Construire le chemin absolu depuis le chemin relatif
            media_file_path = os.path.join(settings.BASE_DIR, 'static', post.media_file_path)
            
            # Vérifier si le fichier existe
            if not os.path.exists(media_file_path):
                print(f"⚠️ Fichier média introuvable: {media_file_path}")
                
                # Essayer avec le dossier media au lieu de static
                media_file_path = os.path.join(settings.MEDIA_ROOT, post.media_file_path)
                if not os.path.exists(media_file_path):
                    print(f"❌ Fichier média introuvable dans media/: {media_file_path}")
                    media_file_path = None
                else:
                    print(f"✅ Fichier trouvé dans media/: {media_file_path}")
            else:
                print(f"✅ Utilisation du fichier média: {media_file_path}")
        except Exception as e:
            print(f"❌ Erreur lors de la récupération du média: {e}")
            media_file_path = None
    
    # Vérification finale du chemin
    if media_file_path:
        if not os.path.exists(media_file_path):
            print(f"⚠️ ATTENTION: Le fichier n'existe pas sur le disque: {media_file_path}")
            media_file_path = None
        else:
            print(f"✅ Fichier confirmé existant: {media_file_path}")
    
    # Publier sur Facebook
    agent = AgentFacebookHelper()
    
    try:
        posted = agent.poster(
            post_text=full_content,
            image_url=media_file_path,  # Peut être None si pas d'image
            cta_url=None
        )
        
        if posted:
            post.status = 'published'
            post.save()
            
            if media_file_path:
                messages.success(request, f"✅ Post '{post.title}' publié avec succès avec image!")
            else:
                messages.success(request, f"✅ Post '{post.title}' publié avec succès (sans image).")
        else:
            messages.error(request, f"❌ Échec de la publication du post '{post.title}'.")
    
    except Exception as e:
        print(f"❌ Erreur lors de la publication: {e}")
        messages.error(request, f"❌ Erreur lors de la publication: {str(e)}")
    
    # Rediriger vers la liste des posts
    return redirect('event_posts', event_id=post.event_id)
    
def update_post_media(request, post_id):
    """Handles adding or updating an image/media file to an EventPost."""
    if request.method == 'POST':
        post = get_object_or_404(EventPost, id=post_id)
        
        # Assume the file is uploaded via 'media_file' field
        media_file = request.FILES.get('media_file')
        
        if media_file:
            # 1. Handle file storage (e.g., save to media folder)
            # You need a FileSystemStorage setup for this.
            
            # --- Placeholder for file saving ---
            from django.core.files.storage import FileSystemStorage
            fs = FileSystemStorage()
            filename = fs.save(media_file.name, media_file)
            
            # 2. Update model field with the new file path
            post.media_file_path = fs.url(filename) # Store the URL/path accessible by the agent
            post.save()

            messages.success(request, "Image ajoutée/modifiée avec succès.")
            return JsonResponse({'status': 'success', 'message': 'Media mis à jour.', 'media_path': post.media_file_path})
        
        return JsonResponse({'status': 'error', 'message': "Aucun fichier n'a été téléversé."}, status=400)
    
    return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée.'}, status=405)

# NOUVELLE VUE POUR LE CALENDRIER DES ÉVÉNEMENTS
@login_required
def event_calendar(request, page_pk):
    """
    Displays the event calendar for a specific page.
    """
    page = get_object_or_404(SocialPage, pk=page_pk, memberships__user=request.user)
    
    # --- 1. Handle Date Navigation ---
    year = int(request.GET.get('year', date.today().year))
    month = int(request.GET.get('month', date.today().month))
    current_date = date(year, month, 1)

    # Calculate previous and next month
    prev_month = current_date - timedelta(days=1)
    prev_month = date(prev_month.year, prev_month.month, 1)
    next_month = current_date + timedelta(days=32)
    next_month = date(next_month.year, next_month.month, 1)
    
    # --- 2. Handle Filters ---
    program_id_str = request.GET.get('program_id')
    event_id_str = request.GET.get('event_id')
    
    program_id = None
    event_id = None
    try:
        if program_id_str:
            program_id = int(program_id_str)
        if event_id_str:
            event_id = int(event_id_str)
    except ValueError:
        pass 
        
    # Filter programs by user (owner of uploaded programs)
    programs = UploadedProgram.objects.filter(user=request.user).order_by('file_name')
    
    # Filter EventPosts - only those from events in user's programs
    event_posts_queryset = EventPost.objects.filter(
        publish_date__isnull=False,
        event__uploaded_program__user=request.user  # KEY FILTER
    )
    
    # Apply additional filters
    if program_id:
        event_posts_queryset = event_posts_queryset.filter(event__uploaded_program_id=program_id)

    if event_id:
        event_posts_queryset = event_posts_queryset.filter(event_id=event_id)
        
    # Filter posts for current month
    posts_in_month = event_posts_queryset.filter(
        publish_date__year=year, 
        publish_date__month=month
    ).select_related('event', 'event__uploaded_program').order_by('publish_date', 'publish_time')
    
    # --- 3. Prepare Data for Calendar View ---
    events_by_day = {}
    for post in posts_in_month:
        day_key = post.publish_date.isoformat() 
        if day_key not in events_by_day:
            events_by_day[day_key] = []
        events_by_day[day_key].append(post)

    # --- 4. Prepare Calendar Grid ---
    cal = calendar.Calendar(firstweekday=calendar.MONDAY)
    month_days = list(cal.monthdatescalendar(year, month))

    # --- 5. Prepare events for dropdown (filtered by user) ---
    events_for_dropdown = Event.objects.filter(
        uploaded_program__user=request.user
    ).select_related('uploaded_program').order_by('titre')
    
    if program_id:
        events_for_dropdown = events_for_dropdown.filter(uploaded_program_id=program_id)

    context = {
        # Filter data
        'programs': programs,
        'events': events_for_dropdown,
        'selected_program_id': program_id,
        'selected_event_id': event_id,
        'page': page,
        
        # Calendar data
        'events_by_day': events_by_day,
        'month_days': month_days,
        'current_date': current_date,
        'today': date.today(),
        'month_name': current_date.strftime('%B %Y'),
        'day_names': ['LUN', 'MAR', 'MER', 'JEU', 'VEN', 'SAM', 'DIM'], 
        
        # Navigation URLs
        'prev_month_url': reverse('event_calendar', kwargs={'page_pk': page_pk}) + f"?year={prev_month.year}&month={prev_month.month}&program_id={program_id_str or ''}&event_id={event_id_str or ''}",
        'next_month_url': reverse('event_calendar', kwargs={'page_pk': page_pk}) + f"?year={next_month.year}&month={next_month.month}&program_id={program_id_str or ''}&event_id={event_id_str or ''}",
    }
    
    return render(request, 'facebook_agent/event_calendar.html', context)


def upload_image_event_post(request, post_id):
    """
    Upload an image file for a specific EventPost and attach it.
    """
    print("image uploading...")
    print(f"Received request: {request.method}, FILES={request.FILES}")

    event_post = get_object_or_404(EventPost, id=post_id)

    if request.method == 'POST' and request.FILES.get('image'):
        uploaded_file = request.FILES['image']

        # 📂 Save file inside static/uploads/events/
        fs = FileSystemStorage(location=os.path.join('media', 'event_posts_images'))
        os.makedirs(fs.location, exist_ok=True)
        filename = fs.save(uploaded_file.name, uploaded_file)

        # Construct the relative URL to access the file later
        relative_url = os.path.join('event_posts_images', filename).replace('\\', '/')

        # Save in the model
        event_post.media_file_path = relative_url
        event_post.local_image = relative_url
        event_post.save()

        messages.success(request, f"Image ajoutée au post : {uploaded_file.name}")
    else:
        print("Aucune image n’a été sélectionnée.")
        messages.error(request, "Aucune image n’a été sélectionnée.")

    # Redirect back to the event post page (or calendar)
    return redirect('event_posts', event_id=event_post.event.id)


def list_dashboard(request):
    """
    Tableau de bord pour lister et gérer les inscriptions aux événements avec filtres et statistiques.
    **CORRIGÉ pour gérer l'erreur DoesNotExist sur UploadedProgram.**
    """
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    programs = get_programs()
    
    # Déterminer le programme initial à afficher
    selected_program_id = request.GET.get('program_id')
    program_info = None

    if selected_program_id:
        # Tenter de récupérer les informations du programme sélectionné par l'utilisateur
        try:
            program_info = UploadedProgram.objects.get(id=selected_program_id)
        except UploadedProgram.DoesNotExist:
            # Si l'ID dans l'URL est invalide, on le réinitialise
            selected_program_id = None
            
    # Si aucun programme n'est sélectionné ou que l'ID était invalide, prendre le premier comme défaut
    if not selected_program_id and programs.exists():
        program_info = programs.first()
        selected_program_id = str(program_info.id)
    elif program_info:
        # S'assurer que l'ID est une chaîne de caractères pour la comparaison dans le template
        selected_program_id = str(program_info.id)
    
    # Obtenir les événements pour le programme sélectionné (pour le filtre déroulant)
    events = get_events_by_program(selected_program_id)
    
    context = {
        'programs': programs,
        'selected_program_id': selected_program_id,
        'events': events,
        'page': default_page,
        # Valeurs initiales des filtres (utilisées pour présélectionner les dropdowns dans le template)
        'filter_event_id': request.GET.get('event_id'),
        'filter_present': request.GET.get('present'),
        'filter_paid': request.GET.get('paid'),
        'program_info': program_info # Maintenant sécurisé
    }
    
    return render(request, 'facebook_agent/list_dashboard.html', context)

def inscription_dashboard(request):
    """
    Displays the list and global statistics of all inscriptions, providing data for 
    client-side filtering and status updates.
    """
    default_page = SocialPage.objects.filter(memberships__user=request.user).first()
    inscriptions_qs = EventInscription.objects.select_related(
        'event', 'event__uploaded_program'
    ).order_by('event__uploaded_program__file_name', 'event__titre', '-inscription_date')
    
    events = Event.objects.all().order_by('titre')
    programs = UploadedProgram.objects.all().prefetch_related('events').order_by('file_name')

    # Calculate Global Inscription Statistics
    global_stats = inscriptions_qs.aggregate(
        total_inscriptions=Count('id'),
        present_count=Count('id', filter=Q(present=True)),
        paid_count=Count('id', filter=Q(paid=True)),
    )
    
    total = global_stats.get('total_inscriptions', 0)
    # Calculate percentages (simplified here)
    if total > 0:
        global_stats['present_percentage'] = round((global_stats['present_count'] / total) * 100, 1)
        global_stats['paid_percentage'] = round((global_stats['paid_count'] / total) * 100, 1)
        global_stats['not_paid_count'] = total - global_stats['paid_count']
    else:
        global_stats.update({'present_percentage': 0, 'paid_percentage': 0, 'not_paid_count': 0})
    
    # Calculate Event Status Statistics
    status_stats = Event.objects.values('status_publication').annotate(
        count=Count('id'),
        total_inscriptions=Count('inscriptions__id', distinct=True) 
    ).order_by('status_publication')

    context = {
        'inscriptions': inscriptions_qs,
        'events': events, 
        'programs': programs,
        'global_stats': global_stats,
        'status_stats': status_stats,
        'page': default_page,
        'status_options': ['validé', 'non_validé', 'en_attente', 'archivé'] 
    }
    
    return render(request, 'facebook_agent/list_dashboard.html', context)

@require_POST
def update_event_status(request, pk):
    """API endpoint to update the status_publication field of an Event."""
    event = get_object_or_404(Event, pk=pk)
    
    try:
        data = json.loads(request.body)
        new_status = data.get('status')
    except json.JSONDecodeError:
        return JsonResponse({"success": False, "error": "Invalid JSON payload"}, status=400)

    valid_statuses = ['validé', 'non_validé', 'en_attente', 'archivé']
    if not new_status or new_status not in valid_statuses:
        return JsonResponse({"success": False, "error": "Invalid status value"}, status=400)

    event.status_publication = new_status
    event.save()
    return JsonResponse({"success": True, "new_status": new_status})

# --- API Endpoint 2: Update Inscription Paid/Present Status ---

@require_POST
def update_inscription_status(request, pk):
    """API endpoint to update the paid or present field of an EventInscription."""
    inscription = get_object_or_404(EventInscription, pk=pk)
    
    try:
        data = json.loads(request.body)
        field = data.get('field') # 'paid' or 'present'
        new_value = data.get('value') # True or False
    except json.JSONDecodeError:
        return JsonResponse({"success": False, "error": "Invalid JSON payload"}, status=400)
    
    if field not in ['paid', 'present']:
        return JsonResponse({"success": False, "error": "Invalid field specified"}, status=400)
    
    if new_value is None or not isinstance(new_value, bool):
        return JsonResponse({"success": False, "error": "Value must be a boolean."}, status=400)

    # Update the attribute dynamically
    setattr(inscription, field, new_value)
    inscription.save()
    return JsonResponse({"success": True, "field": field, "new_value": new_value})


def export_inscriptions_pdf(request):
    """
    Exporte la liste des inscriptions d'un événement spécifique en PDF, triée par nom.
    """
    program_pk = request.GET.get('program_pk')
    event_pk = request.GET.get('event_pk')

    if not program_pk or not event_pk:
        return HttpResponse("Paramètres de filtrage manquants.", status=400)

    try:
        event = get_object_or_404(Event, pk=event_pk, uploaded_program__pk=program_pk)
    except Exception:
        return HttpResponse("Événement introuvable pour ce programme.", status=404)

    # Filtrer et trier les inscriptions : Trier par nom complet (full_name)
    inscriptions = EventInscription.objects.filter(
        event=event
    ).order_by('full_name')

    # --- Configuration de la réponse HTTP pour le PDF ---
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="inscriptions_{event.titre}_{event_pk}.pdf"'

    # --- Initialisation du générateur PDF (ReportLab) ---
    p = canvas.Canvas(response, pagesize=letter)
    width, height = letter # Dimensions de la page (8.5 x 11 inches)

    # Titre
    p.setFont("Helvetica-Bold", 16)
    p.drawString(30, height - 40, f"Liste des Inscriptions : {event.titre}")
    p.setFont("Helvetica", 12)
    p.drawString(30, height - 60, f"Programme: {event.uploaded_program.file_name}")
    p.drawString(30, height - 75, f"Total Inscrits: {inscriptions.count()}")

    p.setFont("Helvetica-Bold", 16)
    p.drawString(30, height - 40, f"Liste des Inscriptions : {event.titre}")
    # --- Dessin du tableau ---
    y_position = height - 100
    line_height = 18
    
    # En-têtes de colonne
    p.setFont("Helvetica-Bold", 10)
    p.drawString(30, y_position, "Nom Complet")
    p.drawString(180, y_position, "Ville")
    p.drawString(250, y_position, "Email")
    p.drawString(420, y_position, "Présent")
    p.drawString(520, y_position, "Payé")
    
    y_position -= 5 # Petite séparation
    p.line(30, y_position, width - 30, y_position) # Ligne de séparation
    y_position -= line_height

    p.setFont("Helvetica", 10)
    
    for inscription in inscriptions:
        # Gérer le saut de page
        if y_position < 40:
            p.showPage() # Nouvelle page
            y_position = height - 40
            
            # Ré-écrire les en-têtes sur la nouvelle page
            p.setFont("Helvetica-Bold", 10)
            p.drawString(30, y_position, "Nom Complet")
            p.drawString(250, y_position, "Email")
            p.drawString(450, y_position, "Présent")
            p.drawString(520, y_position, "Payé")
            y_position -= line_height
            p.setFont("Helvetica", 10)

        # Dessin des données
        p.drawString(30, y_position, inscription.full_name)
        p.drawString(250, y_position, inscription.email)
        
        present_status = "Oui" if inscription.present else "Non"
        paid_status = "Payé" if inscription.paid else "Non Payé"
        
        p.drawString(450, y_position, present_status)
        p.drawString(520, y_position, paid_status)
        
        y_position -= line_height

    # Finaliser le PDF
    p.showPage()
    p.save()
    
    return response


def generate_badge_image(request, inscription_id):
    """
    Génère un badge d'événement au format PNG (Image) pour un ID d'inscription donné,
    avec un style moderne, épuré et lisible.
    """
    from django.shortcuts import get_object_or_404
    from django.contrib.sites.shortcuts import get_current_site
    from django.urls import reverse
    from PIL import Image, ImageDraw, ImageFont
    import qrcode
    from qrcode.constants import ERROR_CORRECT_L
    import io
    from django.http import HttpResponse
    
    # Import your models
    from .models import EventInscription, Event

    inscription = get_object_or_404(EventInscription, pk=inscription_id)
    event = inscription.event

    # ------------------ Badge Configuration ------------------
    # Taille pour un badge imprimable standard (ex: 85x54mm, ici en pixels pour l'écran)
    width, height = 650, 450 
    padding = 35
    
    # Couleurs Clés (Basées sur votre palette)
    primary_green = (74, 155, 126)    # Vert principal
    accent_gold = (200, 168, 130)     # Accent Or
    background_color = (255, 255, 255) # Fond blanc pur pour la modernité
    text_dark = (45, 55, 72)          # Texte sombre (presque noir)
    text_muted = (113, 128, 150)      # Texte muet pour les labels
    
    # ------------------ Font Loading (UNCHANGED) ------------------
    try:
        font_path = 'Inter-Regular.ttf' 
        font_bold_path = 'Inter-Bold.ttf' 
        
        font_extralarge = ImageFont.truetype(font_bold_path, 36) # Nouveau
        font_large = ImageFont.truetype(font_bold_path, 22)
        font_medium_bold = ImageFont.truetype(font_bold_path, 16)
        font_medium = ImageFont.truetype(font_path, 16)
        font_small = ImageFont.truetype(font_path, 12)
    except IOError:
        try:
            # Fallback to Arial
            font_path = 'arial.ttf' 
            font_bold_path = 'arialbd.ttf' 
            
            font_extralarge = ImageFont.truetype(font_bold_path, 36)
            font_large = ImageFont.truetype(font_bold_path, 22)
            font_medium_bold = ImageFont.truetype(font_bold_path, 16)
            font_medium = ImageFont.truetype(font_path, 16)
            font_small = ImageFont.truetype(font_path, 12)
        except IOError:
            print("Warning: Specific font files not found. Using default font.")
            font_extralarge = ImageFont.load_default()
            font_large = ImageFont.load_default()
            font_medium_bold = ImageFont.load_default()
            font_medium = ImageFont.load_default()
            font_small = ImageFont.load_default()

    # Create image
    img = Image.new('RGB', (width, height), color=background_color)
    draw = ImageDraw.Draw(img)
    
    # ------------------ 1. HEADER / Event Title & Accent Strip ------------------
    header_height = 80
    
    # Bande d'accentuation (moderne) - Verticale à gauche
    draw.rectangle([0, 0, 10, height], fill=primary_green)
    
    # Dessiner la zone du titre
    draw.rectangle([0, 0, width, header_height], fill=(245, 245, 245)) # Très légèrement gris
    draw.line([(0, header_height), (width, header_height)], fill=primary_green, width=3)

    event_title = event.titre.upper()
    
    # Calculer la position du texte centré verticalement, décalé à droite de la barre d'accentuation
    bbox = draw.textbbox((0, 0), event_title, font=font_large)
    title_w = bbox[2] - bbox[0]
    title_h = bbox[3] - bbox[1]
    
    title_x = padding + 10 # Décalage après la barre verte
    title_y = (header_height - title_h) / 2
    
    draw.text((title_x, title_y), event_title, font=font_large, fill=text_dark)
    
    # ------------------ 2. MAIN BADGE CONTENT AREA ------------------
    content_x_start = padding + 10 # Laisse un peu d'espace avec la barre verte
    current_y = header_height + 25
    
    # Nom du participant (Le plus grand et le plus important)
    draw.text((content_x_start, current_y), 
              inscription.full_name.upper(), 
              font=font_extralarge, 
              fill=primary_green)
    current_y += 50
    
    # Sous-titre
    draw.text((content_x_start, current_y), 
              "PARTICIPANT OFFICIEL", 
              font=font_medium_bold, 
              fill=text_muted)
    current_y += 40
    
    # Ligne de séparation
    draw.line([(content_x_start, current_y), 
               (width - padding - 10 - 150, current_y)], # S'arrête avant la zone QR
              fill=text_muted, width=1)
    current_y += 20
    
    # ------------------ 3. PARTICIPANT/EVENT DETAILS ------------------
    line_height = 25 
    x_label = content_x_start
    x_value = x_label + 120 # Alignement des valeurs
    
    def draw_info_modern(label, value, y_pos):
        # Label en texte muet (minuscule pour la modernité)
        draw.text((x_label, y_pos), label, font=font_small, fill=text_muted)
        
        # Valeur en texte sombre et gras
        draw.text((x_value, y_pos), str(value), font=font_medium_bold, fill=text_dark)
        
        return y_pos + line_height
    
    # Détails de contact
    current_y = draw_info_modern("EMAIL:", inscription.email, current_y)
    current_y = draw_info_modern("TÉLÉPHONE:", inscription.phone_number or "N/A", current_y)
    
    # Ligne de séparation
    current_y += 10
    draw.line([(content_x_start, current_y), 
               (width - padding - 10 - 150, current_y)], 
              fill=(220, 220, 220), width=1)
    current_y += 20
    
    # Détails de l'événement
    event_date_str = "N/A"
    if hasattr(event, 'date_debut') and event.date_debut:
        if hasattr(event.date_debut, 'strftime'):
            event_date_str = event.date_debut.strftime("%d %B %Y")
    
    event_time_str = event.horaires if hasattr(event, 'horaires') and event.horaires else "N/A"
    
    current_y = draw_info_modern("DATE:", event_date_str, current_y)
    current_y = draw_info_modern("HEURE:", event_time_str, current_y)
    current_y = draw_info_modern("LIEU:", event.lieu or "N/A", current_y)
    
    # ------------------ 4. QR CODE (Déplacé pour l'espace) ------------------
    current_site = get_current_site(request)
    domain = current_site.domain
    # Assurez-vous que 'confirm_presence_for_event' est bien le nom de l'URL pour la confirmation.
    relative_url = reverse('confirm_presence_for_event', kwargs={'inscription_id': inscription.id})
    protocol = 'https' if request.is_secure() else 'http'
    qr_data = f"{protocol}://{domain}{relative_url}"
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=ERROR_CORRECT_L,
        box_size=5, 
        border=1, 
    )
    qr.add_data(qr_data)
    qr.make(fit=True)

    qr_img = qr.make_image(fill_color=primary_green, back_color="white").convert('RGB')
    
    qr_size = 140
    qr_img = qr_img.resize((qr_size, qr_size))
    
    # Positionnement à droite, centré verticalement dans la zone du contenu principal
    qr_x = width - qr_size - padding
    qr_y = header_height + 50 
    
    # Conteneur QR code (bordure accentuée)
    draw.rectangle([qr_x - 5, qr_y - 5, qr_x + qr_size + 5, qr_y + qr_size + 5], 
                  fill='white', outline=accent_gold, width=3)
    img.paste(qr_img, (qr_x, qr_y))
    
    # Label QR code
    qr_label = "SCANNEZ POUR CONFIRMER"
    qr_label_bbox = draw.textbbox((0, 0), qr_label, font=font_small)
    qr_label_w = qr_label_bbox[2] - qr_label_bbox[0]
    draw.text((qr_x + (qr_size - qr_label_w) / 2, qr_y + qr_size + 15), 
              qr_label, font=font_small, fill=text_muted)
    
    # ------------------ 5. Footer (ID & Status) ------------------
    footer_height = 30
    draw.line([(0, height - footer_height), (width, height - footer_height)], fill=accent_gold, width=3)
    
    footer_text = f"BADGE N° {inscription.id:04d}"
    
    if inscription.paid:
        status = "PAID"
    elif event.montant != '':
        status = "UNPAID"
    else:
        status = "Free"

    footer_status = f"STATUT : {status}"

    
    # Aligner à gauche (ID) et à droite (STATUT)
    draw.text((padding, height - footer_height + 8), 
              footer_text, font=font_small, fill=text_dark)
    
    footer_status_bbox = draw.textbbox((0, 0), footer_status, font=font_small)
    footer_status_w = footer_status_bbox[2] - footer_status_bbox[0]
    draw.text((width - padding - footer_status_w, height - footer_height + 8), 
              footer_status, font=font_small, fill=text_dark)

    # ------------------ Return the image ------------------
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    
    return HttpResponse(buffer.getvalue(), content_type="image/png")


def modify_event_post(request, post_id):
    # Get the post instance or return 404
    post = get_object_or_404(EventPost, id=post_id)

    if request.method == 'POST':
        # Retrieve data from the POST request
        title = request.POST.get('title')
        content = request.POST.get('generated_content')
        publish_date_str = request.POST.get('publish_date')
        publish_time_str = request.POST.get('publish_time')
        image_url = request.POST.get('local_image_upload')
        print("image url : ", image_url)
        
        try:
            # 1. Update text fields
            post.title = title
            post.generated_content = content
            
            # 2. Update date field (Converts YYYY-MM-DD string to date object)
            post.publish_date = None
            if publish_date_str:
                post.publish_date = datetime.strptime(publish_date_str, '%Y-%m-%d').date()
            
            # 3. Update time field (Converts HH:MM string to time object)
            post.publish_time = None
            if publish_time_str:
                post.publish_time = datetime.strptime(publish_time_str, '%H:%M').time()
            if image_url:
                
                post.media_file_path=image_url
                post.local_image=image_url
            post.save()
            messages.success(request, f"Le post '{post.title or 'sans titre'}' a été modifié et sauvegardé avec succès. 💾")
        
        except ValueError:
             messages.error(request, "Erreur de format de date ou d'heure. Veuillez vérifier les valeurs et réessayer.")
        
        # Redirect back to the posts list for this event
        return redirect(reverse('event_posts', kwargs={'event_id': post.event.id}))

    # For a direct GET request, redirect to the list page
    messages.error(request, "Accès direct non autorisé. Veuillez utiliser le formulaire de modification.")
    return redirect(reverse('event_posts', kwargs={'event_id': post.event.id}))



# Helper function to sanitize names for filenames
def _slugify_filename(text):
    """Convert string to safe filename slug."""
    text = str(text).lower()
    # Remove non-alphanumeric characters and replace with _
    text = re.sub(r'[^a-z0-9]+', '_', text).strip('_')
    return text

def export_badges_zip(request):
    """
    Exports all event inscriptions' badges as a compressed ZIP folder.
    The folder is named: badges_of_event_[event_titre]_[event_ville]
    Each file is named: [inscrit_full_name]_[event_titre].png
    """
    event_pk = request.GET.get('event_pk')

    if not event_pk:
        return HttpResponse("Veuillez spécifier un événement (event_pk) pour l'exportation.", status=400)

    try:
        # 1. Retrieve the event and its inscriptions
        event = get_object_or_404(Event, pk=event_pk)
        inscriptions = EventInscription.objects.filter(event=event)
    except Exception as e:
        return HttpResponse(f"Erreur lors de la récupération des données: {e}", status=500)

    if not inscriptions.exists():
        return HttpResponse("Aucune inscription trouvée pour cet événement.", status=404)

    # 2. Create in-memory file for the ZIP
    zip_buffer = io.BytesIO()

    # 3. Create the ZIP file
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # Prepare slugs for naming
        event_titre_slug = _slugify_filename(event.titre)
        # ASSUMING Event model has a 'ville' field. If not, use event.lieu or adjust.
        try:
            event_ville_slug = _slugify_filename(event.ville)
        except AttributeError:
            # Fallback if event.ville does not exist
            event_ville_slug = "city" 

        # Loop through all inscriptions
        for inscription in inscriptions:
            # Generate the badge in memory
            badge_png_buffer = generate_badge_image(request, inscription.id)

            # Define badge filename
            inscrit_name_slug = _slugify_filename(inscription.full_name)
            badge_filename = f"{inscrit_name_slug}_{event_titre_slug}.png"

            # Add the badge to the ZIP file
            zipf.writestr(badge_filename, badge_png_buffer.getvalue())

    # 4. Prepare the HTTP response
    zip_buffer.seek(0)

    # Define the compressed folder name (ZIP filename)
    zip_folder_name = f"badges_of_event_{event_titre_slug}_{event_ville_slug}.zip"

    response = HttpResponse(zip_buffer, content_type='application/zip')
    response['Content-Disposition'] = f'attachment; filename="{zip_folder_name}"'

    return response

@require_POST
# def upload_gallery_images(request, program_pk):
#     # Ensure only non-viewer members can upload images
#     if not user_has_nonviewer_membership(request.user):
#         return JsonResponse({'error': 'Permission denied'}, status=403)
#     """
#     Handles the multi-file upload for the image gallery.
#     """
#     program = get_object_or_404(UploadedProgram, pk=program_pk)

#     # 'gallery_files' est le nom de l'input dans le template program_result.html
#     uploaded_files = request.FILES.getlist('gallery_files') 

#     if not uploaded_files:
#         messages.error(request, "Veuillez sélectionner au moins une image.")
#         return redirect(reverse('program_result', kwargs={'program_id': program_pk}))

#     images_saved = 0
#     for file in uploaded_files:
#         try:
#             # Création d'une nouvelle instance GalleryImage pour chaque fichier
#             GalleryImage.objects.create(
#                 program=program,
#                 image=file,
#                 name=file.name # Utiliser le nom du fichier comme nom de l'image
#             )
#             images_saved += 1
#         except Exception as e:
#             print(f"Error saving file {file.name}: {e}")

#     if images_saved > 0:
#         messages.success(request, f"{images_saved} image(s) ajoutée(s) à la galerie du programme.")
#     else:
#         messages.error(request, "Aucune image n'a pu être sauvegardée.")

#     # Redirection vers l'onglet galerie
#     return redirect(reverse('program_result', kwargs={'program_id': program_pk}) + '#gallery-tab-pane')

# def get_gallery_images_api(request, program_pk):
#     """
#     API endpoint to retrieve gallery images for AJAX/Modal use.
#     """
#     # Programme non nécessaire si le PK est dans l'URL, juste pour la vérification
#     # program = get_object_or_404(UploadedProgram, pk=program_pk) 
#     images = GalleryImage.objects.filter(program_id=program_pk).order_by('-uploaded_at')

#     data = [{
#         'id': img.id,
#         'url': img.image.url,
#         'name': img.name,
#     } for img in images]

#     return JsonResponse({'images': data})

@require_POST # Assurez-vous que from django.views.decorators.http import require_POST est importé
def upload_global_gallery_images(request):
    """
    Gère l'upload des images qui ne sont pas liées à un programme spécifique.
    Elles sont considérées comme des images de la Galerie Globale.
    """
    # Block viewers from uploading global gallery images
    try:
        has_manage = PageMembership.objects.filter(user=request.user).exclude(role='viewer').exists()
    except Exception:
        has_manage = False
    if not has_manage:
        messages.error(request, "Vous n\'avez pas la permission d\'uploader des images.")
        return redirect(reverse('manage_gallery'))

    uploaded_files = request.FILES.getlist('gallery_files')
    
    if not uploaded_files:
        messages.error(request, "Veuillez sélectionner au moins une image.")
        # Rediriger vers la page d'upload avec l'onglet actif
        return redirect(reverse('upload_program_view') + '#gallery-tab-pane')

    images_saved = 0
    try:
        with transaction.atomic():
            for file in uploaded_files:
                # Création d'une nouvelle instance GalleryImage
                # Assurez-vous que votre modèle GalleryImage a un champ 'program' qui accepte NULL/BLANK
                # ou un champ 'is_global' pour distinguer les images globales.
                GalleryImage.objects.create(
                    # program=None, # Décommentez si votre champ program n'est pas NULL
                    image=file,
                    name=file.name,
                    # is_global=True # Utilisez ceci si vous avez ce champ booléen
                )
                images_saved += 1
            
            if images_saved > 0:
                messages.success(request, f"{images_saved} image(s) ajoutée(s) à la galerie globale.")
            else:
                messages.error(request, "Aucune image n'a pu être sauvegardée.")
                
    except Exception as e:
        messages.error(request, f"Erreur lors de l'enregistrement des images : {e}")
        
    # Redirection vers l'onglet galerie globale
    return redirect(reverse('upload_program_view') + '#gallery-tab-pane')
def _generate_qr_code(request, data, filename_prefix, object_id):
    """
    Helper function to generate a QR code, save it, and return the relative path.
    """
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        qr_img = qr.make_image(fill_color="black", back_color="white")
        
        qr_dir = os.path.join(settings.BASE_DIR, 'static', 'images', 'qrcodes')
        os.makedirs(qr_dir, exist_ok=True)
        
        clean_prefix = "".join(c for c in filename_prefix if c.isalnum() or c in (' ', '-', '_')).rstrip().replace(' ', '_')
        
        qr_filename = f"qr_{clean_prefix}_{object_id}.png"
        qr_path = os.path.join(qr_dir, qr_filename)
        qr_img.save(qr_path)
        
        return f"images/qrcodes/{qr_filename}"
        
    except Exception as e:
        print(f"Error generating QR code: {e}")
        return None

@login_required
@non_viewer_on_any_page_required
@require_POST
def update_event_details(request, event_pk):
    """
    Handles the submission of the event details modification form from the modal.
    """
    event = get_object_or_404(Event, pk=event_pk)
    
    try:
        # Update text fields from the form
        event.titre = request.POST.get('titre', event.titre)
        event.description = request.POST.get('description', event.description)
        event.lieu = request.POST.get('lieu', event.lieu)
        event.ville = request.POST.get('ville', event.ville)
        
        # Update datetime fields with careful parsing
        date_debut_str = request.POST.get('date_debut')
        if date_debut_str:
            event.date_debut = _parse_date(date_debut_str)
            
        date_fin_str = request.POST.get('date_fin')
        if date_fin_str:
            event.date_fin = _parse_date(date_fin_str)

        # Save all changes to the database
        event.save()
        messages.success(request, f"Les détails de l'événement '{event.titre}' ont été mis à jour.")
    
    except Exception as e:
        messages.error(request, f"Une erreur est survenue lors de la mise à jour : {e}")

    # Redirect the user back to the results page for that program
    return redirect('program_results', program_id=event.uploaded_program.id)


@login_required
@role_required('admin') # <-- SET TO ADMIN ONLY
@require_POST
def delete_all_event_posts(request, event_pk):
    """
    Supprime tous les posts planifiés pour un événement spécifique.
    """
    event = get_object_or_404(Event, pk=event_pk) # Assurez-vous que le modèle Event est importé
    
    # Vérifie que la requête est bien un POST (sécurité)
    if request.method == 'POST':
        # Suppression atomique (tout ou rien)
        with transaction.atomic():
            # Supprime tous les objets EventPost liés à cet événement
            deleted_count, _ = EventPost.objects.filter(event=event).delete()
            
        messages.success(request, f"**{deleted_count}** posts planifiés pour l'événement '{event.titre}' ont été supprimés.")
        
        # Redirection vers la liste des posts (qui sera maintenant vide ou filtrée)
        return redirect('event_posts', event_pk=event_pk)

    return redirect('event_posts', event_pk=event_pk)


@login_required
def manage_profile(request):
    """
    Allows a user to view and update their profile information and change their password.
    """
    user = request.user
    
    if request.method == 'POST':
        # Check which form was submitted
        if 'update_details' in request.POST:
            details_form = UserDetailsForm(request.POST, instance=user)
            password_form = PasswordChangeForm(user) # Re-initialize empty password form
            if details_form.is_valid():
                details_form.save()
                messages.success(request, 'Your profile details have been updated successfully.')
                return redirect('manage_profile')
        elif 'change_password' in request.POST:
            password_form = PasswordChangeForm(user, request.POST)
            details_form = UserDetailsForm(instance=user) # Re-initialize details form
            if password_form.is_valid():
                updated_user = password_form.save()
                # Important: Update the session to prevent the user from being logged out
                update_session_auth_hash(request, updated_user)
                messages.success(request, 'Your password has been changed successfully.')
                return redirect('manage_profile')
    else:
        details_form = UserDetailsForm(instance=user)
        password_form = PasswordChangeForm(user)

    context = {
        'details_form': details_form,
        'password_form': password_form,
        'page': SocialPage.objects.filter(memberships__user=request.user).first() # For the sidebar
    }
    return render(request, 'facebook_agent/profile.html', context)


#####################################################
#            Endpoints for ReactAPP                 #
#####################################################


#
# --- PUBLIC API (V2) - Adapted from FastAPI for Mobile App ---
#

def add_cors_header(response):
    """Helper function to add a permissive CORS header for public APIs."""
    response['Access-Control-Allow-Origin'] = '*'
    response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    response['Access-Control-Allow-Headers'] = 'Content-Type'
    return response

@require_GET
def api_v2_get_programs(request):
    """
    PUBLIC API: Gets a list of all programs with their event count.
    Adapted from: GET /programs
    """
    try:
        # Use Django ORM's annotate to count related events efficiently
        programs_qs = UploadedProgram.objects.annotate(
            total_events=Count('events')
        ).values(
            'id', 
            'file_name', 
            'uploaded_at', 
            'total_events'
        ).order_by('-uploaded_at')

        response = JsonResponse({'programs': list(programs_qs)})
    except Exception as e:
        response = JsonResponse({'error': f'An unexpected error occurred: {str(e)}'}, status=500)
    
    return add_cors_header(response)

@require_GET
def api_v2_get_program_events(request, program_id):
    """
    PUBLIC API: Gets all events for a specific program.
    Adapted from: GET /programs/{program_id}/events
    """
    try:
        # First, ensure the program exists. get_object_or_404 is a clean way to do this.
        get_object_or_404(UploadedProgram, pk=program_id)
        
        # Filter events based on the program_id
        events_qs = Event.objects.filter(uploaded_program_id=program_id).values(
            'id', 
            'titre', 
            'description'
        )
        
        response = JsonResponse({"events": list(events_qs)})
    except Exception as e:
        response = JsonResponse({'error': f'An unexpected error occurred: {str(e)}'}, status=500)
        
    return add_cors_header(response)

@require_GET
def api_v2_get_event_details(request, event_id):
    """
    PUBLIC API: Gets detailed information for a specific event, including inscription counts.
    Adapted from: GET /events/{event_id}
    """
    try:
        # We fetch the single event and annotate it with inscription counts in one query
        event = Event.objects.annotate(
            total_inscriptions=Count('inscriptions'),
            total_presents=Count('inscriptions', filter=Q(inscriptions__present=True))
        ).get(pk=event_id)
        
        event_data = {
            "id": event.id,
            "titre": event.titre,
            "date_debut": event.date_debut,
            "date_fin": event.date_fin,
            "description": event.description,
            "langue": event.langue,
            "total_inscriptions": event.total_inscriptions,
            "total_presents": event.total_presents,
        }
        
        response = JsonResponse({"event": event_data})
        
    except Event.DoesNotExist:
        response = JsonResponse({"error": "Event not found"}, status=404)
    except Exception as e:
        response = JsonResponse({'error': f'An unexpected error occurred: {str(e)}'}, status=500)
        
    return add_cors_header(response)

@csrf_exempt
@require_POST
def api_v2_mark_present(request):
    """
    PUBLIC API: Marks an inscription as present.
    Adapted from: POST /events/mark_present
    """
    try:
        # Django receives the raw body, so we need to parse it as JSON
        data = json.loads(request.body)
        inscription_id = data.get("inscription_id")
        
        if not inscription_id:
            return add_cors_header(JsonResponse({"error": "inscription_id is required."}, status=400))
        
        # Use select_related to efficiently fetch the event's title
        inscription = EventInscription.objects.select_related('event').get(pk=inscription_id)
        
        if inscription.present:
            response = JsonResponse({
                "status": "already_marked",
                "message": f"{inscription.full_name} is already marked as present."
            })
        else:
            inscription.present = True
            inscription.save()
            response = JsonResponse({
                "status": "success",
                "message": f"{inscription.full_name} has been marked as present."
            }, status=201)
            
    except json.JSONDecodeError:
        response = JsonResponse({"error": "Invalid JSON in request body."}, status=400)
    except EventInscription.DoesNotExist:
        response = JsonResponse({"error": "Inscription not found."}, status=404)
    except Exception as e:
        response = JsonResponse({'error': f"An unexpected server error occurred: {str(e)}"}, status=500)

    return add_cors_header(response)