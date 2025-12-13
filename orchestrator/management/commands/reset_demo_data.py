
from django.core.management.base import BaseCommand
from orchestrator.models import Client, SocialAccount, Workflow, Execution, ClientWorkflow, Task, AgentConfig

class Command(BaseCommand):
    help = 'Supprime toutes les données de démo (Clients, Workflows, Exécutions) pour repartir à zéro.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Forcer la suppression sans demande de confirmation',
        )

    def handle(self, *args, **options):
        if not options['force']:
            self.stdout.write(self.style.WARNING("⚠️  ATTENTION : Vous allez supprimer TOUTES les données (Clients, Workflows, Historique)."))
            confirm = input("Êtes-vous sûr ? Tapez 'OUI' pour confirmer : ")
            if confirm != 'OUI':
                self.stdout.write(self.style.ERROR("Annulé."))
                return

        self.stdout.write("🧹 Nettoyage en cours...")

        # 1. Executions & Tasks
        count_tasks = Task.objects.all().delete()[0]
        count_execs = Execution.objects.all().delete()[0]
        self.stdout.write(f"   - Supprimé {count_tasks} Tâches")
        self.stdout.write(f"   - Supprimé {count_execs} Exécutions")

        # 2. Configurations agents & Workflows liés
        ClientWorkflow.objects.all().delete()
        AgentConfig.objects.all().delete()
        
        # 3. Comptes Sociaux
        count_social = SocialAccount.objects.all().delete()[0]
        self.stdout.write(f"   - Supprimé {count_social} Comptes Sociaux")

        # 4. Clients
        count_clients = Client.objects.all().delete()[0]
        self.stdout.write(f"   - Supprimé {count_clients} Clients")

        # 5. Workflows (Templates)
        count_workflows = Workflow.objects.all().delete()[0]
        self.stdout.write(f"   - Supprimé {count_workflows} Workflows (Templates)")

        self.stdout.write(self.style.SUCCESS("✨ Base de données nettoyée avec succès ! Prêt pour une nouvelle démo."))
