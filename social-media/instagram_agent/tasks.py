# instagram_agent/tasks.py

from django.utils import timezone
from django.conf import settings
from django.urls import reverse
from django.contrib.sites.shortcuts import get_current_site
from datetime import datetime, time, date, timedelta
import traceback # For detailed error logging

# App Imports
from apps.models import SocialPage # Assuming SocialPage is in 'apps'
from .models import EventPost, EventInscription, ContactFormSubmission
from .agents import AgentInstagramHelper

# --- Task Functions ---

def publish_scheduled_instagram_posts():
    """
    Checks for and publishes scheduled Instagram EventPosts.
    Iterates through all active Instagram pages.
    """
    now = timezone.now()
    print(f"\n[{now}] INSTAGRAM PUBLISH TASK: Checking for posts to publish...")

    # Find posts marked as 'accepted' whose scheduled datetime is in the past
    posts_to_publish = EventPost.objects.filter(
        status='accepted',
        publish_date__lte=now.date(),
        publish_time__lte=now.time() # Simple check, might need timezone awareness refinement
    ).select_related('event', 'event__uploaded_program') # Optimize DB query

    if not posts_to_publish.exists():
        print(f"--- INSTAGRAM PUBLISH TASK: No accepted posts due for publishing.")
        return

    print(f"--- INSTAGRAM PUBLISH TASK: Found {posts_to_publish.count()} post(s) potentially ready for publishing.")

    published_count = 0
    failed_count = 0
    skipped_count = 0

    # Group posts by SocialPage to reuse AgentHelper instance
    posts_by_page = {}
    for post in posts_to_publish:
        # Determine the target SocialPage (this linkage needs careful thought)
        # Assuming Event -> UploadedProgram -> User -> SocialPage (Instagram)
        # This might be inefficient or incorrect depending on your exact structure.
        # It's better if EventPost or Event directly links to SocialPage.
        # Fallback: Find the first Instagram page associated with the event's owner
        try:
            target_page = SocialPage.objects.filter(
                user=post.event.uploaded_program.user,
                platform='instagram'
            ).first() # Or use a specific link if Event model has it

            if target_page:
                if target_page.pk not in posts_by_page:
                    posts_by_page[target_page.pk] = []
                posts_by_page[target_page.pk].append(post)
            else:
                print(f"--- INSTAGRAM PUBLISH TASK: Skipping Post ID {post.id} - No associated Instagram page found for user {post.event.uploaded_program.user.username}.")
                skipped_count += 1
                post.status = 'failed' # Mark as failed if no target page
                post.save(update_fields=['status'])


        except Exception as e:
            print(f"--- INSTAGRAM PUBLISH TASK: Error finding page for Post ID {post.id}: {e}. Skipping.")
            skipped_count += 1
            post.status = 'failed'
            post.save(update_fields=['status'])


    # Process posts page by page
    for page_pk, posts in posts_by_page.items():
        print(f"--- Processing {len(posts)} post(s) for Page ID {page_pk} ---")
        agent = AgentInstagramHelper(social_page_id=page_pk)
        if not agent.is_configured:
            print(f"--- INSTAGRAM PUBLISH TASK: Agent not configured for Page ID {page_pk}. Skipping {len(posts)} posts.")
            failed_count += len(posts)
            # Mark posts as failed
            EventPost.objects.filter(pk__in=[p.pk for p in posts]).update(status='failed')
            continue

        for post in posts:
             # Double check datetime condition, considering potential timezone issues
            scheduled_datetime = timezone.make_aware(
                datetime.combine(post.publish_date, post.publish_time),
                # Use project's timezone; ensure settings.TIME_ZONE is correct
                timezone.get_current_timezone()
            )

            if scheduled_datetime > now:
                # print(f"--- INSTAGRAM PUBLISH TASK: Post ID {post.id} is scheduled for the future ({scheduled_datetime}). Skipping.")
                # This case should ideally not happen due to the initial query, but good safety check.
                skipped_count += 1
                continue

            print(f"--- Attempting to publish Post ID {post.id} for event '{post.event.titre}'...")
            try:
                image_to_publish = post.get_image_url()
                if not image_to_publish:
                    print(f"❌ INSTAGRAM PUBLISH TASK: Failed Post ID {post.id} - No image URL available.")
                    post.status = 'failed'
                    failed_count += 1
                else:
                    # Make URL absolute if it's relative (e.g., local media URL)
                    if image_to_publish.startswith('/'):
                        # Need request context or SITE_URL from settings
                        base_url = getattr(settings, 'SITE_URL', '')
                        image_to_publish = urljoin(base_url, image_to_publish)

                    full_content = f"{post.title}\n\n{post.generated_content}"
                    is_reel = False # Add logic to detect if it should be a Reel (e.g., based on image_url extension)

                    published_media_id = agent.poster(
                        post_text=full_content,
                        image_url=image_to_publish,
                        is_reel=is_reel
                    )

                    if published_media_id:
                        post.status = 'published'
                        post.published_at = timezone.now()
                        post.post_id_on_platform = published_media_id
                        print(f"✅ INSTAGRAM PUBLISH TASK: Successfully published Post ID {post.id} (Media ID: {published_media_id}).")
                        published_count += 1
                    else:
                        print(f"❌ INSTAGRAM PUBLISH TASK: Failed to publish Post ID {post.id} via agent.")
                        post.status = 'failed'
                        failed_count += 1

            except Exception as e:
                print(f"❌ INSTAGRAM PUBLISH TASK: Error publishing Post ID {post.id}: {e}")
                traceback.print_exc() # Print full traceback for debugging
                post.status = 'failed'
                failed_count += 1
            finally:
                 # Save status change regardless of outcome inside the loop
                 post.save(update_fields=['status', 'published_at', 'post_id_on_platform'])


    print(f"--- INSTAGRAM PUBLISH TASK FINISHED ---")
    print(f"   Published: {published_count}")
    print(f"   Failed: {failed_count}")
    print(f"   Skipped (No Page / Future Date): {skipped_count}")


def process_instagram_engagement():
    """
    Fetches and processes new comments and DMs for all active Instagram pages.
    """
    now = timezone.now()
    print(f"\n[{now}] INSTAGRAM ENGAGEMENT TASK: Starting...")

    active_ig_pages = SocialPage.objects.filter(platform='instagram') # Add filter for 'active' status if you have one

    if not active_ig_pages.exists():
        print(f"--- INSTAGRAM ENGAGEMENT TASK: No active Instagram pages found.")
        return

    processed_pages = 0
    for page in active_ig_pages:
        print(f"--- Processing engagement for page: {page.name} (ID: {page.pk})... ---")
        agent = AgentInstagramHelper(social_page_id=page.pk)
        if not agent.is_configured:
            print(f"--- INSTAGRAM ENGAGEMENT TASK: Agent not configured for page {page.name}. Skipping.")
            continue

        try:
            agent.process_new_comments_and_reply()
            agent.process_inbox_conversations() # Placeholder for DM logic
            processed_pages += 1
        except Exception as e:
            print(f"❌ INSTAGRAM ENGAGEMENT TASK: Error processing page {page.name}: {e}")
            traceback.print_exc()

    print(f"--- INSTAGRAM ENGAGEMENT TASK FINISHED: Processed {processed_pages}/{active_ig_pages.count()} active pages.")


def send_appointment_reminders():
    """Sends email reminders for appointments scheduled for the next day."""
    # This task seems generic, potentially move to 'apps' or a core 'notifications' app
    # For now, keeping it here but noting it might need relocation.
    # Ensure EMAIL settings are configured in Django settings.py
    print(f"\n[{timezone.now()}] APPOINTMENT REMINDER TASK: Starting...")
    tomorrow = timezone.now().date() + timedelta(days=1)

    # Filter ContactFormSubmissions for appointments tomorrow that haven't had reminders sent
    submissions_to_remind = ContactFormSubmission.objects.filter(
        form_type='appointment',
        appointment_date=tomorrow,
        reminder_sent=False,
        email__isnull=False # Ensure there's an email to send to
    ).exclude(email__exact='')

    if not submissions_to_remind.exists():
        print(f"--- APPOINTMENT REMINDER TASK: No reminders to send for {tomorrow}.")
        return

    print(f"--- APPOINTMENT REMINDER TASK: Found {submissions_to_remind.count()} appointments for {tomorrow}. Sending reminders...")
    sent_count = 0
    failed_count = 0

    from django.core.mail import send_mail # Import here

    for sub in submissions_to_remind:
        try:
            subject = f"Rappel de Rendez-vous - Demain ({sub.appointment_date.strftime('%d/%m')})"
            appointment_time_str = sub.appointment_time.strftime('%H:%M') if sub.appointment_time else "Heure non spécifiée"
            message = f"""Bonjour {sub.name},

Ceci est un rappel pour votre rendez-vous prévu demain, le {sub.appointment_date.strftime('%d %B %Y')} à {appointment_time_str}.

Commentaires éventuels : {sub.message or 'Aucun'}

Cordialement,
L'équipe de [Votre Nom d'Entreprise]
""" # Replace placeholder name

            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL, # Sender from settings
                [sub.email], # Recipient
                fail_silently=False,
            )
            sub.reminder_sent = True
            sub.save(update_fields=['reminder_sent'])
            sent_count += 1
            print(f"--- Reminder sent to {sub.email} for appointment ID {sub.id}.")

        except Exception as e:
            failed_count += 1
            print(f"❌ Error sending reminder for submission ID {sub.id} to {sub.email}: {e}")

    print(f"--- APPOINTMENT REMINDER TASK FINISHED: Sent {sent_count}, Failed {failed_count}.")
