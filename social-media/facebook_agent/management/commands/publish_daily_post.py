# facebook_agent/management/commands/publish_daily_post.py

from django.core.management.base import BaseCommand
from django.utils import timezone
from facebook_agent.models import ScheduledPost
from facebook_agent.agents import AgentFacebookHelper

class Command(BaseCommand):
    help = 'Génère et publie le post de l\'IA pour le jour actuel.'

    def handle(self, *args, **options):
        # Utilise un jour de la semaine en anglais, comme défini dans le modèle
        current_day = timezone.now().strftime('%A').lower()
        
        self.stdout.write(f"[{timezone.now()}] Recherche de posts planifiés pour {current_day}...")
        
        try:
            scheduled_post = ScheduledPost.objects.get(day_of_week=current_day)
            
            agent = AgentFacebookHelper()
            
            # 1. Gérer le texte du post (générer s'il n'existe pas)
            if not scheduled_post.post_text:
                new_post_text = agent.generate_unique_post(
                    scheduled_post.post_idea,
                    scheduled_post.last_post_text if scheduled_post.status == 'published' else None
                )
                if not new_post_text:
                    self.stdout.write(self.style.WARNING("Post non généré par l'IA, annulation de la publication."))
                    return
                scheduled_post.post_text = new_post_text
            
            # 2. Définir l'URL de l'image statique
            # REMPLACEZ 'images/votre_image.jpg' par le chemin réel de votre image dans le dossier static
            image_path = r'C:\Users\Liad Tech\Desktop\django\firstdjangoproject\firstdjangoproject\static\images\image de post.jpg'  # Chemin absolu de l'image
            # 3. Appeler la fonction 'poster' pour publier le post
            success = agent.poster(scheduled_post.post_text, image_path)
            
            if success:
                # Mettre à jour le statut du post en base de données si la publication réussit
                scheduled_post.status = 'published'
                scheduled_post.published_date = timezone.now().date()
                scheduled_post.save()
                self.stdout.write(self.style.SUCCESS(f"✅ Post généré et publié avec succès pour {current_day}."))
            else:
                self.stdout.write(self.style.ERROR(f"❌ Échec de la publication du post pour {current_day}."))
                
        except ScheduledPost.DoesNotExist:
            self.stdout.write(f"Aucun post planifié trouvé pour {current_day}.")
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Une erreur inattendue est survenue : {e}"))