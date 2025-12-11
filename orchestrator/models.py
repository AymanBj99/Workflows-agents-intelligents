from django.db import models
from django.utils import timezone
import uuid


# =====================================================================
# 1. AGENT
# =====================================================================
# ============================================
# 1. AGENT (compatible avec système des agents)
# ============================================

class Agent(models.Model):
    """
    Représente un agent réel provenant du répertoire:
    backend/agents/

    agent_key doit correspondre EXACTEMENT à :
        @register_agent("data_parser")
        @register_agent("text_formatter")
        ...

    config contient les paramètres attendus par l’agent :
        extract_fields, remove_nulls, prompt, url, headers, etc.
    """

    # Type général de l’agent (catégorisation)
    AGENT_TYPES = [
        ("LLM", "LLM Agent"),
        ("API", "API Agent"),
        ("PYTHON", "Python Script Agent"),
        ("LOGIC", "Logic / Condition Agent"),
        ("CUSTOM", "Custom Agent"),
    ]

    name = models.CharField(max_length=150)

    # type général (LLM / API / Python script…)
    type = models.CharField(max_length=20, choices=AGENT_TYPES)

    # identifiant unique qui doit matcher le registre
    # ex : "data_parser", "text_formatter", "api_fetcher"
    agent_key = models.CharField(max_length=100, unique=True)

    # configuration JSON dynamique propre à chaque agent
    # exemples :
    # {"extract_fields": ["email","city"], "remove_nulls": true}
    # {"prompt": "explain this text"}
    # {"url": "...", "headers": {...}}
    config = models.JSONField(default=dict, blank=True)

    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.name} [{self.agent_key}]"



# =====================================================================
# 2. WORKFLOW
# =====================================================================
class Workflow(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)
    graph = models.JSONField()  # nodes + edges
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# =====================================================================
# 3. EXECUTION (instance d'exécution d'un workflow)
# =====================================================================
class Execution(models.Model):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

    STATE_CHOICES = [
        (PENDING, "Pending"),
        (RUNNING, "Running"),
        (COMPLETED, "Completed"),
        (FAILED, "Failed"),
    ]

    workflow = models.ForeignKey(Workflow, on_delete=models.CASCADE)

    state = models.CharField(max_length=20, choices=STATE_CHOICES, default=PENDING)

    # outputs de chaque node
    context = models.JSONField(default=dict)

    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Execution {self.id} of {self.workflow.name}"


# =====================================================================
# 4. TASK (exécution d'un node)
# =====================================================================
class Task(models.Model):
    # États possibles d'une task
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

    TASK_STATES = [
        (PENDING, "Pending"),
        (RUNNING, "Running"),
        (COMPLETED, "Completed"),
        (FAILED, "Failed"),
    ]

    # Identifiant externe (UUID envoyé au worker)
    task_uuid = models.CharField(max_length=100, unique=True)

    # Exécution à laquelle appartient cette task
    execution = models.ForeignKey(
        "Execution",
        on_delete=models.CASCADE,
        related_name="tasks"
    )

    # Node ID dans le workflow (ex : "A", "B", "C")
    node_id = models.CharField(max_length=50)

    # 🔥 Agent à exécuter (data_parser, formatter, llm, api_caller, etc.)
    agent_key = models.CharField(max_length=100, null=True, blank=True)
    config = models.JSONField(default=dict, blank=True, null=True)

    # État de la task
    state = models.CharField(max_length=20, choices=TASK_STATES, default=PENDING)

    # Inputs récupérés via StateManager
    input = models.JSONField(default=dict)

    # Output retourné par le worker
    output = models.JSONField(default=dict, blank=True, null=True)

    # En cas d’erreur
    error = models.JSONField(default=dict, blank=True, null=True)

    # Dates
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Task {self.node_id} [{self.task_uuid}] ({self.state})"


# =====================================================================
# 5. CLIENT (Entreprise - Multi-tenant)
# =====================================================================
class Client(models.Model):
    """
    Représente une entreprise cliente.
    Chaque client peut avoir plusieurs comptes réseaux sociaux et workflows.
    """
    name = models.CharField(max_length=200, help_text="Nom de l'entreprise")
    slug = models.SlugField(unique=True, help_text="Identifiant URL unique")
    owner = models.ForeignKey(
        'auth.User',
        on_delete=models.CASCADE,
        related_name='owned_clients',
        help_text="Propriétaire du compte client"
    )
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


# =====================================================================
# 6. SOCIAL ACCOUNT (Compte réseau social)
# =====================================================================
class SocialAccount(models.Model):
    """
    Représente un compte/page sur un réseau social.
    Lié à un Client et contient les credentials d'accès API.
    """
    PLATFORM_CHOICES = [
        ('facebook', 'Facebook'),
        ('instagram', 'Instagram'),
        ('tiktok', 'TikTok'),
        ('linkedin', 'LinkedIn'),
    ]

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='social_accounts',
        help_text="Client propriétaire de ce compte"
    )
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    name = models.CharField(max_length=150, help_text="Nom de la page/compte")
    page_id = models.CharField(max_length=255, help_text="ID de la page sur la plateforme")
    access_token = models.TextField(help_text="Token d'accès API")
    app_id = models.CharField(max_length=255, blank=True, null=True)
    app_secret = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('client', 'platform', 'page_id')
        ordering = ['client', 'platform', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_platform_display()}) - {self.client.name}"


# =====================================================================
# 7. AGENT CONFIG (Configuration spécifique par compte social)
# =====================================================================
class AgentConfig(models.Model):
    """
    Configuration d'agent associée à un compte social.
    Permet de définir les paramètres spécifiques pour chaque agent sur chaque compte.
    """
    social_account = models.ForeignKey(
        SocialAccount,
        on_delete=models.CASCADE,
        related_name='agent_configs',
        help_text="Compte social associé"
    )
    agent_key = models.CharField(
        max_length=100,
        help_text="Clé de l'agent (ex: facebook_messenger, instagram_dm, lead_extractor)"
    )
    config = models.JSONField(
        default=dict,
        blank=True,
        help_text="Configuration JSON spécifique à l'agent"
    )
    is_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('social_account', 'agent_key')
        ordering = ['social_account', 'agent_key']

    def __str__(self):
        return f"{self.agent_key} for {self.social_account.name}"


# =====================================================================
# 8. CLIENT WORKFLOW (Workflow associé à un client)
# =====================================================================
class ClientWorkflow(models.Model):
    """
    Associe un workflow à un client avec une configuration spécifique.
    Permet d'avoir des instances de workflow par client.
    """
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='client_workflows'
    )
    workflow = models.ForeignKey(
        Workflow,
        on_delete=models.CASCADE,
        related_name='client_instances'
    )
    social_account = models.ForeignKey(
        SocialAccount,
        on_delete=models.CASCADE,
        related_name='workflows',
        null=True,
        blank=True,
        help_text="Compte social source pour ce workflow"
    )
    is_active = models.BooleanField(default=True)
    schedule = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Cron expression pour exécution planifiée (ex: '0 */6 * * *')"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('client', 'workflow', 'social_account')

    def __str__(self):
        return f"{self.workflow.name} for {self.client.name}"