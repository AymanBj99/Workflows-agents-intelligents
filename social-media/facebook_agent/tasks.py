# facebook_agent/tasks.py

from django.utils import timezone
from .models import ScheduledPost, FacebookComment, MessengerMessage, PostIdea, ResponseTemplate, Event, EventPost
from .agents import AgentFacebookHelper
from datetime import datetime, timedelta
from django.shortcuts import get_object_or_404
from django.conf import settings # Import settings
import os

def publish_scheduled_posts_task():
    """
    Publie les posts planifiés (statut 'accepted') qui correspondent à la date et à l'heure actuelles.
    """
    now = timezone.now()
    posts_to_publish = PostIdea.objects.filter(
        day=now.date(),
        publish_time__lte=now.time(),
        status='accepted'
    ).order_by('publish_time', 'post_number')

    if not posts_to_publish.exists():
        # Pas de print ici pour éviter le bruit
        return

    print(f"[{now}] Facebook: Trouvé {posts_to_publish.count()} post(s) à publier.")
    agent = AgentFacebookHelper()

    for post in posts_to_publish:
        cta_url = agent.get_cta_url("appointment")

        try:
            if not post.content:
                post.content = post.idea
            
            success = agent.poster(post_text=post.content, image_url=post.image_url, cta_url=cta_url)

            if success:
                post.status = 'published'
                post.published_at = now
                print(f"✅ Facebook: Post ID {post.id} publié avec succès.")
            else:
                post.status = 'failed'
                print(f"❌ Facebook: Échec de la publication du post ID {post.id}.")
            
            post.save()

        except Exception as e:
            print(f"❌ Facebook: Erreur inattendue lors de la publication du post {post.id}: {e}")
            post.status = 'failed'
            post.save()


def process_engagement_tasks():
    """
    Tâche unifiée pour récupérer et traiter les commentaires et la boîte de réception.
    """
    print(f"[{timezone.now()}] Facebook: Lancement des tâches d'engagement...")

    agent = AgentFacebookHelper()

    try:
        agent.process_inbox_conversations()
        agent.process_new_comments_and_reply()

    except Exception as e:
        print(f"❌ Facebook: Erreur lors des tâches d'engagement : {e}")


def publish_event_post():
    print(f"[{timezone.now()}] Facebook: Vérification des posts d'événements à publier..." )
    now = timezone.now()
    posts=EventPost.objects.filter(publish_date=now.date())
    # print("posts to publish:", posts.count())
    if not posts.exists():
        return 0
    for post in posts:
        # print("time zone :", timezone.make_aware(datetime.combine(post.publish_date, post.publish_time)))
        # print("now :", now)
        # print(timezone.make_aware(datetime.combine(post.publish_date, post.publish_time))<=now)
        if timezone.make_aware(datetime.combine(post.publish_date, post.publish_time)) <= now and post.status!='published':
            print("publishing post id:", post.id)
            title=post.title
            content=post.generated_content
            full_content=f"{title}\n\n{content}\n"
            media_file=None
            if post.media_file_path:
                media_file=post.media_file_path
                media_file= os.path.join(os.path.join(settings.BASE_DIR, 'static'), media_file)

            agent=AgentFacebookHelper()
            posted=agent.poster(
                full_content,
                image_url=media_file if media_file != '' else None,
                cta_url=None
            )
            if posted:
                post.status='published'
                post.save()    
            print("event id :", post.event_id)
            print("event", post.event)

            