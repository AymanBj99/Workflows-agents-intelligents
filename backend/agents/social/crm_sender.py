"""
CRM Sender Agent
Envoie les leads vers un système CRM externe via API.
"""

from backend.agents.base import AgentBase
from backend.agents.registry import register_agent
import requests
import json


@register_agent("crm_sender")
class CRMSenderAgent(AgentBase):
    """
    Agent pour envoyer les leads vers un CRM.
    
    Config attendue:
        - crm_endpoint: URL de l'API CRM
        - api_key: (optionnel) Clé d'API pour l'authentification
        - headers: (optionnel) Headers HTTP additionnels
        - batch_mode: (optionnel) Envoyer tous les leads en un seul appel (défaut: False)
    """
    
    def validate(self):
        if 'crm_endpoint' not in self.config:
            raise ValueError("Missing required config: crm_endpoint")
    
    def run(self, inputs):
        leads = inputs.get('leads', [])
        endpoint = self.config['crm_endpoint']
        api_key = self.config.get('api_key', '')
        custom_headers = self.config.get('headers', {})
        batch_mode = self.config.get('batch_mode', False)
        
        # Construire les headers
        headers = {
            'Content-Type': 'application/json',
            **custom_headers
        }
        if api_key:
            headers['Authorization'] = f'Bearer {api_key}'
        
        results = []
        errors = []
        
        if batch_mode:
            # Envoyer tous les leads en une seule requête
            try:
                response = requests.post(
                    endpoint,
                    json={'leads': leads},
                    headers=headers,
                    timeout=60
                )
                results.append({
                    'batch': True,
                    'count': len(leads),
                    'status_code': response.status_code,
                    'success': response.ok
                })
            except requests.RequestException as e:
                errors.append({'batch': True, 'error': str(e)})
        else:
            # Envoyer chaque lead individuellement
            for i, lead in enumerate(leads):
                try:
                    response = requests.post(
                        endpoint,
                        json=lead,
                        headers=headers,
                        timeout=30
                    )
                    results.append({
                        'index': i,
                        'sender_id': lead.get('sender_id'),
                        'status_code': response.status_code,
                        'success': response.ok
                    })
                except requests.RequestException as e:
                    errors.append({
                        'index': i,
                        'sender_id': lead.get('sender_id'),
                        'error': str(e)
                    })
        
        success_count = sum(1 for r in results if r.get('success'))
        
        return {
            "success": len(errors) == 0,
            "sent_count": success_count,
            "total_leads": len(leads),
            "results": results,
            "errors": errors
        }
