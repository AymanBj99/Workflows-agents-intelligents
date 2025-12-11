# from apscheduler.schedulers.background import BackgroundScheduler
# from django.apps import AppConfig
# from django.conf import settings
# import sys
# import os

# class FacebookAgentConfig(AppConfig):
#     default_auto_field = 'django.db.models.BigAutoField'
#     name = 'facebook_agent'

#     def ready(self):
#         if 'runserver' not in sys.argv or 'migrate' in sys.argv:
#             return

#         from . import tasks
        
#         scheduler = BackgroundScheduler(timezone=settings.TIME_ZONE)

#         # Tâche unifiée pour les commentaires et messages : toutes les minutes.
#         scheduler.add_job(
#             tasks.process_engagement_tasks,
#             trigger='interval',
#             minutes=1,
#             id='process_engagement',
#             replace_existing=True
#         )
        
#         # Tâche de publication des posts : toutes les 5 minutes pour plus de précision.
#         scheduler.add_job(
#             tasks.publish_scheduled_posts_task,
#             trigger='interval',
#             minutes=5,
#             id='publish_scheduled_posts',
#             replace_existing=True
#         )

#         scheduler.start() bn-zizo