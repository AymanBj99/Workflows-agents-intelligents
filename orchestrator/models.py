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
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    CANCELLED = "CANCELLED"

    STATE_CHOICES = [
        (PENDING, "Pending"),
        (RUNNING, "Running"),
        (COMPLETED, "Completed"),
        (FAILED, "Failed"),
        (RETRYING, "Retrying"),
        (CANCELLED, "Cancelled"),
    ]

    # 🔥 Identifiant externe unique pour communication Redis/worker
    task_uuid = models.CharField(max_length=255, default=uuid.uuid4)

    # 🔽 Infos internes
    execution = models.ForeignKey(Execution, on_delete=models.CASCADE, related_name="tasks")
    node_id = models.CharField(max_length=100)
    agent = models.ForeignKey(Agent, on_delete=models.SET_NULL, null=True, blank=True)

    state = models.CharField(max_length=20, choices=STATE_CHOICES, default=PENDING)

    input = models.JSONField(default=dict, blank=True)
    output = models.JSONField(blank=True, null=True)
    error = models.JSONField(blank=True, null=True)

    retries = models.IntegerField(default=0)
    max_retries = models.IntegerField(default=3)

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Task {self.node_id} (Execution {self.execution.id})"

