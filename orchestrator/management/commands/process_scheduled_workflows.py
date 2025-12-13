
import time
import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from orchestrator.models import ClientWorkflow, Execution
from orchestrator.services import execute_client_workflow

class Command(BaseCommand):
    help = 'Lanceur de tâches planifiées pour les workflows'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('🕒 Démarrage du Scheduler...'))
        
        while True:
            try:
                self.check_and_run_workflows()
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'❌ Erreur Scheduler: {e}'))
            
            # Attendre 1 minute avant le prochain cycle
            time.sleep(60)

    def check_and_run_workflows(self):
        # Récupérer tous les workflows actifs avec une schedule définie
        active_workflows = ClientWorkflow.objects.filter(is_active=True).exclude(schedule__isnull=True).exclude(schedule__exact='')
        
        for cw in active_workflows:
            # Pour la démo, on considère une schedule simple "X minutes" ou on force l'exécution toutes les 5 mins par défaut
            # Idéalement: utiliser une librairie comme `croniter` pour parser cw.schedule
            
            # Vérifier la dernière exécution COMPLETED ou FAILED
            last_exec = Execution.objects.filter(workflow=cw.workflow).order_by('-started_at').first()
            
            should_run = False
            
            if not last_exec:
                should_run = True
            else:
                # Si tourné il y a plus de 5 minutes (intervalle arbitraire pour la démo si pas de cron complexe)
                # Amélioration: parser cw.schedule
                delta = timezone.now() - last_exec.started_at
                if delta.total_seconds() > 300: # 5 minutes
                    should_run = True
            
            if should_run:
                self.stdout.write(f'🚀 Lancement auto: {cw}')
                execute_client_workflow(cw, source='scheduler')
            else:
                # self.stdout.write(f'💤 Skip {cw} (Déjà tourné récemment)')
                pass
