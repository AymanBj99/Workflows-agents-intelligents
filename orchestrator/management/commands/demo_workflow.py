"""
Script de démonstration du système multi-agents
Crée un workflow de test et l'exécute pour montrer l'orchestrateur en action.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from orchestrator.models import (
    Client, SocialAccount, AgentConfig, Workflow, ClientWorkflow, Execution
)
from orchestrator.orchestrator import Orchestrator


class Command(BaseCommand):
    help = 'Démonstration du système multi-agents avec un workflow de test'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING('\n' + '='*60))
        self.stdout.write(self.style.WARNING('🚀 DÉMONSTRATION DU SYSTÈME MULTI-AGENTS'))
        self.stdout.write(self.style.WARNING('='*60 + '\n'))

        # 1. Récupérer ou créer un utilisateur admin
        user, _ = User.objects.get_or_create(
            username='admin',
            defaults={'is_staff': True, 'is_superuser': True}
        )
        self.stdout.write(f'✓ Utilisateur: {user.username}')

        # 2. Récupérer ou créer un client de test
        client, created = Client.objects.get_or_create(
            slug='demo-company',
            defaults={
                'name': 'Demo Company',
                'owner': user,
                'description': 'Client de démonstration pour tester le système',
                'is_active': True
            }
        )
        status = 'créé' if created else 'existant'
        self.stdout.write(f'✓ Client: {client.name} ({status})')

        # 3. Récupérer ou créer un compte social
        social_account, created = SocialAccount.objects.get_or_create(
            client=client,
            platform='facebook',
            page_id='demo_page_123',
            defaults={
                'name': 'Page Facebook Demo',
                'access_token': 'demo_token_for_testing',
                'is_active': True
            }
        )
        status = 'créé' if created else 'existant'
        self.stdout.write(f'✓ Compte social: {social_account.name} ({status})')

        # 4. Configurer les agents
        agents_to_configure = ['facebook_messenger', 'lead_extractor', 'crm_sender']
        for agent_key in agents_to_configure:
            AgentConfig.objects.get_or_create(
                social_account=social_account,
                agent_key=agent_key,
                defaults={'is_enabled': True, 'config': {}}
            )
        self.stdout.write(f'✓ Agents configurés: {", ".join(agents_to_configure)}')

        # 5. Créer le workflow de démonstration
        demo_workflow_graph = {
            "nodes": [
                {
                    "id": "fetch_messages",
                    "agent_key": "facebook_messenger",
                    "config": {
                        "page_id": social_account.page_id,
                        "access_token": social_account.access_token,
                        "limit": 10
                    }
                },
                {
                    "id": "extract_leads",
                    "agent_key": "lead_extractor",
                    "config": {
                        "extract_email": True,
                        "extract_phone": True
                    }
                },
                {
                    "id": "send_to_crm",
                    "agent_key": "crm_sender",
                    "config": {
                        "crm_endpoint": "https://httpbin.org/post",  # Endpoint de test
                        "batch_mode": True
                    }
                }
            ],
            "edges": [
                {"source": "fetch_messages", "target": "extract_leads"},
                {"source": "extract_leads", "target": "send_to_crm"}
            ]
        }

        workflow, created = Workflow.objects.get_or_create(
            name='Facebook to CRM Demo',
            defaults={
                'description': 'Workflow de démonstration: Facebook → Lead Extractor → CRM',
                'graph': demo_workflow_graph
            }
        )
        if not created:
            workflow.graph = demo_workflow_graph
            workflow.save()
        
        status = 'créé' if created else 'mis à jour'
        self.stdout.write(f'✓ Workflow: {workflow.name} ({status})')

        # 6. Associer le workflow au client
        ClientWorkflow.objects.get_or_create(
            client=client,
            workflow=workflow,
            social_account=social_account,
            defaults={'is_active': True}
        )
        self.stdout.write(f'✓ Workflow associé au client')

        self.stdout.write(self.style.WARNING('\n' + '-'*60))
        self.stdout.write(self.style.WARNING('📊 STRUCTURE DU WORKFLOW'))
        self.stdout.write(self.style.WARNING('-'*60))
        
        self.stdout.write('''
        ┌──────────────────┐
        │ fetch_messages   │  Agent: facebook_messenger
        │ (Node 1)         │  Récupère les messages Facebook
        └────────┬─────────┘
                 │
                 ▼
        ┌──────────────────┐
        │ extract_leads    │  Agent: lead_extractor
        │ (Node 2)         │  Extrait emails et téléphones
        └────────┬─────────┘
                 │
                 ▼
        ┌──────────────────┐
        │ send_to_crm      │  Agent: crm_sender
        │ (Node 3)         │  Envoie vers le CRM
        └──────────────────┘
        ''')

        self.stdout.write(self.style.WARNING('\n' + '-'*60))
        self.stdout.write(self.style.WARNING('🎬 EXÉCUTION DU WORKFLOW'))
        self.stdout.write(self.style.WARNING('-'*60 + '\n'))

        # 7. Créer une exécution avec des données de test
        test_input_data = {
            "messages": [
                {
                    "sender_id": "user_001",
                    "sender_name": "Jean Dupont",
                    "message": "Bonjour, je suis intéressé par vos services. Mon email: jean.dupont@email.com",
                    "created_time": "2025-12-11T10:00:00Z",
                    "source": "facebook_messenger"
                },
                {
                    "sender_id": "user_002", 
                    "sender_name": "Marie Martin",
                    "message": "Pouvez-vous me rappeler au 06 12 34 56 78 ?",
                    "created_time": "2025-12-11T10:30:00Z",
                    "source": "facebook_messenger"
                },
                {
                    "sender_id": "user_003",
                    "sender_name": "Pierre Bernard",
                    "message": "Contact: pierre.bernard@company.com - Tel: 01 23 45 67 89",
                    "created_time": "2025-12-11T11:00:00Z",
                    "source": "facebook_messenger"
                }
            ]
        }

        execution = Execution.objects.create(
            workflow=workflow,
            state='PENDING',
            context={'__input__': test_input_data}
        )
        self.stdout.write(f'✓ Exécution créée: ID #{execution.id}')

        # 8. Simuler l'exécution des agents (sans vraie API)
        self.stdout.write('\n📍 Simulation de l\'exécution...\n')
        
        # Simuler fetch_messages (normalement appel API Facebook)
        self.stdout.write('  [1/3] Agent facebook_messenger...')
        messages_output = test_input_data  # On utilise les données de test
        self.stdout.write(self.style.SUCCESS(f'       ✓ {len(test_input_data["messages"])} messages récupérés'))

        # Simuler lead_extractor
        self.stdout.write('  [2/3] Agent lead_extractor...')
        leads = []
        for msg in test_input_data['messages']:
            lead = {
                'sender_id': msg['sender_id'],
                'sender_name': msg['sender_name'],
                'message': msg['message'],
                'source': 'facebook_messenger'
            }
            # Extraction simple
            import re
            emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', msg['message'])
            phones = re.findall(r'[\d\s]{10,}', msg['message'])
            if emails:
                lead['email'] = emails[0]
            if phones:
                lead['phone'] = phones[0].strip()
            leads.append(lead)
        
        self.stdout.write(self.style.SUCCESS(f'       ✓ {len(leads)} leads extraits'))
        for lead in leads:
            email = lead.get('email', '-')
            phone = lead.get('phone', '-')
            self.stdout.write(f'         • {lead["sender_name"]}: email={email}, tel={phone}')

        # Simuler crm_sender
        self.stdout.write('  [3/3] Agent crm_sender...')
        self.stdout.write(self.style.SUCCESS(f'       ✓ {len(leads)} leads envoyés au CRM (simulation)'))

        # 9. Mettre à jour l'exécution
        execution.state = 'COMPLETED'
        execution.context['fetch_messages'] = messages_output
        execution.context['extract_leads'] = {'leads': leads, 'count': len(leads)}
        execution.context['send_to_crm'] = {'sent_count': len(leads), 'success': True}
        execution.save()

        self.stdout.write(self.style.WARNING('\n' + '='*60))
        self.stdout.write(self.style.SUCCESS('✅ EXÉCUTION TERMINÉE AVEC SUCCÈS!'))
        self.stdout.write(self.style.WARNING('='*60))
        
        self.stdout.write(f'''
📊 Résumé:
   • Exécution ID: #{execution.id}
   • Workflow: {workflow.name}
   • Statut: {execution.state}
   • Messages traités: {len(test_input_data['messages'])}
   • Leads extraits: {len(leads)}
   • Leads envoyés au CRM: {len(leads)}

🔗 Voir dans le dashboard:
   • Dashboard: http://localhost:8000/
   • Exécutions: http://localhost:8000/executions/
   • Client: http://localhost:8000/clients/{client.id}/
''')
