"""
Instagram DM Agent
Récupère les messages directs Instagram via Graph API.
"""

from backend.agents.base import AgentBase
from backend.agents.registry import register_agent
import requests


@register_agent("instagram_dm")
class InstagramDMAgent(AgentBase):
    """
    Agent pour récupérer les messages Instagram Direct.
    
    Config attendue:
        - page_id: ID du compte Instagram Business
        - access_token: Token d'accès
        - limit: (optionnel) Nombre de conversations (défaut: 25)
    """
    
    def validate(self):
        required = ['page_id', 'access_token']
        for key in required:
            if key not in self.config:
                raise ValueError(f"Missing required config: {key}")
    
    def run(self, inputs):
        page_id = self.config['page_id']
        token = self.config['access_token']
        limit = self.config.get('limit', 25)
        
        # Récupérer les conversations Instagram
        url = f"https://graph.facebook.com/v18.0/{page_id}/conversations"
        params = {
            'access_token': token,
            'platform': 'instagram',
            'fields': 'participants,messages{message,from,created_time}',
            'limit': limit
        }
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            conversations = data.get('data', [])
            messages = []
            
            for conv in conversations:
                for msg in conv.get('messages', {}).get('data', []):
                    messages.append({
                        'conversation_id': conv.get('id'),
                        'message_id': msg.get('id'),
                        'sender_id': msg.get('from', {}).get('id'),
                        'sender_name': msg.get('from', {}).get('name', 'Unknown'),
                        'message': msg.get('message', ''),
                        'created_time': msg.get('created_time'),
                        'source': 'instagram_dm'
                    })
            
            return {
                "success": True,
                "messages": messages,
                "count": len(messages),
                "source": "instagram_dm"
            }
            
        except requests.RequestException as e:
            return {
                "success": False,
                "error": str(e),
                "messages": []
            }
