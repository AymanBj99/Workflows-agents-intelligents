"""
Workflow Templates
Templates de workflows prédéfinis pour les cas d'usage courants des réseaux sociaux.
"""


# =====================================================================
# TEMPLATE: Facebook Messenger → CRM
# =====================================================================
FACEBOOK_TO_CRM_TEMPLATE = {
    "name": "Facebook Messenger → CRM",
    "description": "Récupère les messages Facebook Messenger et envoie les leads vers le CRM",
    "graph": {
        "nodes": [
            {
                "id": "fetch_messages",
                "agent_key": "facebook_messenger",
                "config": {}  # page_id et access_token seront injectés depuis SocialAccount
            },
            {
                "id": "extract_leads",
                "agent_key": "lead_extractor",
                "config": {
                    "extract_email": True,
                    "extract_phone": True,
                    "min_message_length": 5
                }
            },
            {
                "id": "send_to_crm",
                "agent_key": "crm_sender",
                "config": {}  # crm_endpoint sera configuré par le client
            }
        ],
        "edges": [
            {"source": "fetch_messages", "target": "extract_leads"},
            {"source": "extract_leads", "target": "send_to_crm"}
        ]
    }
}


# =====================================================================
# TEMPLATE: Instagram DM → CRM
# =====================================================================
INSTAGRAM_TO_CRM_TEMPLATE = {
    "name": "Instagram DM → CRM",
    "description": "Récupère les DMs Instagram et envoie les leads vers le CRM",
    "graph": {
        "nodes": [
            {
                "id": "fetch_dms",
                "agent_key": "instagram_dm",
                "config": {}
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
                "config": {}
            }
        ],
        "edges": [
            {"source": "fetch_dms", "target": "extract_leads"},
            {"source": "extract_leads", "target": "send_to_crm"}
        ]
    }
}


# =====================================================================
# TEMPLATE: Multi-Platform → CRM (Facebook + Instagram)
# =====================================================================
MULTI_PLATFORM_TO_CRM_TEMPLATE = {
    "name": "Multi-Platform → CRM",
    "description": "Récupère les messages de Facebook et Instagram, fusionne et envoie au CRM",
    "graph": {
        "nodes": [
            {
                "id": "fetch_facebook",
                "agent_key": "facebook_messenger",
                "config": {}
            },
            {
                "id": "fetch_instagram",
                "agent_key": "instagram_dm",
                "config": {}
            },
            {
                "id": "merge_messages",
                "agent_key": "data_merger",
                "config": {"merge_key": "messages"}
            },
            {
                "id": "extract_leads",
                "agent_key": "lead_extractor",
                "config": {}
            },
            {
                "id": "send_to_crm",
                "agent_key": "crm_sender",
                "config": {}
            }
        ],
        "edges": [
            {"source": "fetch_facebook", "target": "merge_messages"},
            {"source": "fetch_instagram", "target": "merge_messages"},
            {"source": "merge_messages", "target": "extract_leads"},
            {"source": "extract_leads", "target": "send_to_crm"}
        ]
    }
}


# =====================================================================
# REGISTRY DES TEMPLATES
# =====================================================================
WORKFLOW_TEMPLATES = {
    "facebook_to_crm": FACEBOOK_TO_CRM_TEMPLATE,
    "instagram_to_crm": INSTAGRAM_TO_CRM_TEMPLATE,
    "multi_platform_to_crm": MULTI_PLATFORM_TO_CRM_TEMPLATE,
}


def get_template(template_key: str) -> dict:
    """Récupère un template de workflow par sa clé."""
    return WORKFLOW_TEMPLATES.get(template_key)


def list_templates() -> list:
    """Liste tous les templates disponibles."""
    return [
        {
            "key": key,
            "name": template["name"],
            "description": template["description"]
        }
        for key, template in WORKFLOW_TEMPLATES.items()
    ]
