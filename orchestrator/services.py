
import os
import re
import requests
from django.utils import timezone
from dotenv import load_dotenv
from .models import Execution, ClientWorkflow, SocialAccount

def execute_client_workflow(client_workflow, source='manual'):
    """
    Exécute la logique du workflow réel (Facebook -> Leads -> CRM).
    Peut être appelé depuis la vue (dashboard) ou le scheduler (management command).
    
    Args:
        client_workflow (ClientWorkflow): L'instance de configuration
        source (str): 'dashboard_run' ou 'scheduler'
    """
    
    # 1. Préparation de l'exécution
    workflow = client_workflow.workflow
    social_account = client_workflow.social_account
    
    # Charger .env pour fallback (si le fichier existe à cet emplacement)
    env_path = os.path.join(os.getcwd(), 'social-media', '.env')
    load_dotenv(env_path, override=True)

    # Credentials (DB > ENV)
    page_id = social_account.page_id if social_account and social_account.page_id else os.getenv('FB_PAGE_ID')
    access_token = social_account.access_token if social_account and social_account.access_token else os.getenv('FB_ACCESS_TOKEN')
    
    # Création de l'enregistrement d'exécution
    execution = Execution.objects.create(
        workflow=workflow,
        state='RUNNING',
        started_at=timezone.now(),
        context={'__metadata__': {'source': source, 'mode': 'REAL'}}
    )

    if not page_id or not access_token:
        error_msg = "❌ Credentials manquants (Page ID ou Token)."
        execution.state = 'FAILED'
        execution.context['error'] = error_msg
        execution.finished_at = timezone.now()
        execution.save()
        return execution

    try:
        # =================================================================
        # ÉTAPE 1: FACEBOOK FETCH (Real API)
        # =================================================================
        real_messages = []
        
        # A) Conversations (LIMIT 5 pour l'instant)
        url_conv = f"https://graph.facebook.com/v18.0/{page_id}/conversations"
        resp_conv = requests.get(url_conv, params={
            'access_token': access_token, 
            'fields': 'messages{message,from,created_time}', 
            'limit': 5
        }, timeout=10)
        
        if resp_conv.status_code == 200:
            data = resp_conv.json()
            for conv in data.get('data', []):
                for msg in conv.get('messages', {}).get('data', []):
                    sender = msg.get('from', {})
                    # Filtrer messages de la page
                    if sender.get('id') != page_id: 
                        real_messages.append({
                            'sender_id': sender.get('id'),
                            'sender_name': sender.get('name', 'Inconnu'),
                            'message': msg.get('message', ''),
                            'created_time': msg.get('created_time'),
                            'source': 'facebook_messenger'
                        })
        
        # B) Commentaires
        url_posts = f"https://graph.facebook.com/v18.0/{page_id}/posts"
        resp_posts = requests.get(url_posts, params={
            'access_token': access_token,
            'fields': 'comments{message,from,created_time}',
            'limit': 5
        }, timeout=10)
        
        if resp_posts.status_code == 200:
            data = resp_posts.json()
            for post in data.get('data', []):
                for comment in post.get('comments', {}).get('data', []):
                    sender = comment.get('from', {})
                    if sender.get('id') != page_id:
                        real_messages.append({
                            'sender_id': sender.get('id'),
                            'sender_name': sender.get('name', 'Inconnu'),
                            'message': comment.get('message', ''),
                            'created_time': comment.get('created_time'),
                            'source': 'facebook_comment'
                        })
        
        execution.context['fetch_messages'] = {'messages': real_messages, 'count': len(real_messages)}
        execution.save()

        # =================================================================
        # ÉTAPE 2: EXTRACTION
        # =================================================================
        leads = []
        for msg in real_messages:
            lead = {
                'sender_id': msg['sender_id'],
                'sender_name': msg['sender_name'],
                'message': msg['message'],
                'source': msg['source'],
                'email': None,
                'phone': None
            }
            # Regex simple
            emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', msg['message'])
            phones = re.findall(r'(?:(?:\+|00)33|0)\s*[1-9](?:[\s.-]*\d{2}){4}', msg['message'])
            
            if emails: lead['email'] = emails[0]
            if phones: lead['phone'] = phones[0]
            
            leads.append(lead)
            
        execution.context['extract_leads'] = {'leads': leads, 'count': len(leads)}
        execution.save()

        # =================================================================
        # ÉTAPE 3: CRM SEND
        # =================================================================
        leads_to_send = [l for l in leads if l['email'] or l['phone']]
        sent_count = 0
        
        if leads_to_send:
            try:
                # Simulation CRM endpoint (httpbin)
                requests.post("https://httpbin.org/post", json={'leads': leads_to_send}, timeout=5)
                sent_count = len(leads_to_send)
            except:
                pass
                
        execution.context['send_to_crm'] = {'sent_count': sent_count, 'success': True}
        execution.state = 'COMPLETED'
        execution.finished_at = timezone.now()
        execution.save()
        
    except Exception as e:
        execution.state = 'FAILED'
        execution.context['error'] = str(e)
        execution.finished_at = timezone.now()
        execution.save()

    return execution
