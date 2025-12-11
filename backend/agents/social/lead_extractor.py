"""
Lead Extractor Agent
Extrait les informations de leads à partir des messages des réseaux sociaux.
"""

from backend.agents.base import AgentBase
from backend.agents.registry import register_agent
import re
from datetime import datetime


@register_agent("lead_extractor")
class LeadExtractorAgent(AgentBase):
    """
    Agent pour extraire les leads depuis les messages.
    
    Config attendue:
        - extract_email: (optionnel) Tenter d'extraire les emails (défaut: True)
        - extract_phone: (optionnel) Tenter d'extraire les téléphones (défaut: True)
        - min_message_length: (optionnel) Longueur minimale du message (défaut: 5)
    """
    
    def validate(self):
        # Pas de config requise, tout est optionnel
        pass
    
    def run(self, inputs):
        messages = inputs.get('messages', [])
        extract_email = self.config.get('extract_email', True)
        extract_phone = self.config.get('extract_phone', True)
        min_length = self.config.get('min_message_length', 5)
        
        leads = []
        
        for msg in messages:
            message_text = msg.get('message', '')
            
            # Ignorer les messages trop courts
            if len(message_text) < min_length:
                continue
            
            lead = {
                'sender_id': msg.get('sender_id'),
                'sender_name': msg.get('sender_name'),
                'message': message_text,
                'timestamp': msg.get('created_time'),
                'source': msg.get('source', 'unknown'),
                'conversation_id': msg.get('conversation_id'),
                'extracted_at': datetime.now().isoformat()
            }
            
            # Extraction d'email
            if extract_email:
                email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                emails = re.findall(email_pattern, message_text)
                if emails:
                    lead['email'] = emails[0]
            
            # Extraction de téléphone
            if extract_phone:
                phone_pattern = r'[\+]?[(]?[0-9]{1,3}[)]?[-\s\.]?[(]?[0-9]{1,3}[)]?[-\s\.]?[0-9]{3,6}[-\s\.]?[0-9]{3,6}'
                phones = re.findall(phone_pattern, message_text)
                if phones:
                    lead['phone'] = phones[0].strip()
            
            leads.append(lead)
        
        return {
            "success": True,
            "leads": leads,
            "count": len(leads),
            "source_count": len(messages)
        }
