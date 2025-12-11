# instagram_agent/apps.py

from django.apps import AppConfig
from django.conf import settings
import sys

class InstagramAgentConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'instagram_agent'
    verbose_name = "Instagram Agent" # Nicer name for admin

    def ready(self):
        """
        Called when Django starts. Used here to potentially initialize the scheduler.
        """
        # --- Scheduler Initialization ---
        # This approach assumes you have a central scheduler defined elsewhere
        # (e.g., in your project's main __init__.py or a dedicated scheduling app)
        # and you are just ADDING jobs here.

        # Check if running the development server and not during migrations etc.
        is_runserver = 'runserver' in sys.argv
        is_testing = 'test' in sys.argv
        # Add other commands to exclude if needed (e.g., 'collectstatic')

        # Only schedule jobs when running the main server process
        # Check for RELOADER_MAIN to avoid scheduling twice in development
        import os
        run_main = os.environ.get('RUN_MAIN', None) == 'true'

        if is_runserver and run_main and not is_testing:
            print("--- Initializing Instagram Agent Scheduler Jobs ---")
            try:
                # Import your central scheduler instance
                # Replace 'your_project_name.scheduler' with the actual path
                from firstdjangoproject import scheduler # Assuming scheduler is in project root __init__.py
                from . import tasks

                # Schedule Instagram Engagement Task (e.g., every 5 minutes)
                scheduler.add_job(
                    tasks.process_instagram_engagement,
                    trigger='interval',
                    minutes=5,
                    id='instagram_engagement_processor', # Unique ID
                    replace_existing=True,
                    misfire_grace_time=60 # Allow 1 min delay if scheduler missed trigger
                )
                print("   - Scheduled: Instagram Engagement Processing (Every 5 mins)")

                # Schedule Instagram Post Publishing Task (e.g., every 2 minutes)
                scheduler.add_job(
                    tasks.publish_scheduled_instagram_posts,
                    trigger='interval',
                    minutes=2,
                    id='instagram_post_publisher', # Unique ID
                    replace_existing=True,
                    misfire_grace_time=30 # Allow 30s delay
                )
                print("   - Scheduled: Instagram Post Publishing (Every 2 mins)")

                # Schedule Appointment Reminders (e.g., once daily)
                # Note: This might belong in a more general app
                scheduler.add_job(
                    tasks.send_appointment_reminders,
                    trigger='cron', # Use 'cron' for daily tasks
                    hour=7,        # e.g., Run at 7:00 AM server time
                    minute=0,
                    id='appointment_reminder_sender', # Unique ID
                    replace_existing=True,
                    misfire_grace_time=3600 # Allow 1 hour delay
                )
                print("   - Scheduled: Appointment Reminders (Daily at 7:00 AM)")

                # Start scheduler only if it wasn't started already
                # (The central scheduler module should handle this)
                # if not scheduler.running:
                #     scheduler.start()
                #     print("--- Scheduler Started ---")

            except ImportError:
                print("--- WARNING: Central scheduler not found. Instagram background tasks will not run. ---")
            except Exception as e:
                print(f"--- ERROR setting up Instagram scheduler jobs: {e} ---")
