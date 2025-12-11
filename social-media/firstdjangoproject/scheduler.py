from apscheduler.schedulers.background import BackgroundScheduler
from django.conf import settings

# Import tasks from BOTH apps
from instagram_agent import tasks as instagram_tasks
from facebook_agent import tasks as facebook_tasks
from apps import tasks as landing_page_tasks 


def start():
    """Initializes and starts the centralized scheduler."""
    scheduler = BackgroundScheduler(timezone=settings.TIME_ZONE)
    
    print("--- Initialisation du scheduler central ---")

    # --- Instagram Tasks ---
    print("-> Planification des tâches Instagram...")
    scheduler.add_job(
        instagram_tasks.process_engagement_tasks,
        trigger='interval',
        minutes=10,
        id='process_instagram_engagement', # Unique ID!
        replace_existing=True   
    )
    scheduler.add_job(
        instagram_tasks.publish_scheduled_posts_task,
        trigger='interval',
        minutes=10,
        id='publish_instagram_posts', # Unique ID!
        replace_existing=True
    )

    # --- Facebook Tasks ---
    print("-> Planification des tâches Facebook...")
    scheduler.add_job(
        facebook_tasks.process_engagement_tasks,
        trigger='interval',
        minutes=2,
        id='process_facebook_engagement', # Unique ID!
        replace_existing=True
    )
    # scheduler.add_job(
    #     facebook_tasks.publish_scheduled_posts_task,
    #     trigger='interval',
    #     minutes=2,
    #     id='publish_facebook_posts', # Unique ID!
    #     replace_existing=True
    # )
    scheduler.add_job(
        facebook_tasks.publish_event_post,
        trigger='interval',
        minutes=1,
        id='publish_event_post', # Unique ID!
        replace_existing=True
    )

    
    scheduler.add_job(
        landing_page_tasks.send_daily_reminders,
        trigger='cron',
        hour=7,  # 7 AM
        id='send_daily_rdv_reminders', 
        replace_existing=True   
    )
    scheduler.start()
    print("--- Scheduler démarré avec les tâches de Facebook et Instagram. ---")