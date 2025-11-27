from django.db import models


# ------------------------------------------------------
# 1. AGENT (défini par l'équipe "Système d’Agents")
# ------------------------------------------------------
class Agent(models.Model):
    AGENT_TYPES = [
        ("LLM", "LLM Agent"),
        ("API", "API Agent"),
        ("PYTHON", "Python Script Agent"),
        ("LOGIC", "Logic / Condition Agent"),
    ]

    name = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=AGENT_TYPES)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.name} ({self.type})"


# ------------------------------------------------------
# 2. WORKFLOW (créé via ReactFlow → stocke le graphe)
# ------------------------------------------------------
class Workflow(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)

    # Le JSON contenant nodes + edges :
    # {
    #   "nodes": [...],
    #   "edges": [...]
    # }
    graph = models.JSONField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ------------------------------------------------------
# 3. EXECUTION (une instance d’exécution)
# ------------------------------------------------------
class Execution(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("RUNNING", "Running"),
        ("COMPLETED", "Completed"),
        ("FAILED", "Failed"),
    ]

    workflow = models.ForeignKey(Workflow, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    # Contexte global : outputs de chaque node
    context = models.JSONField(default=dict)

    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Execution {self.id} of {self.workflow.name}"


# ------------------------------------------------------
# 4. TASK (un node du workflow en exécution)
# ------------------------------------------------------
class Task(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("RUNNING", "Running"),
        ("COMPLETED", "Completed"),
        ("FAILED", "Failed"),
    ]

    execution = models.ForeignKey(Execution, on_delete=models.CASCADE)
    node_id = models.CharField(max_length=100)
    agent = models.ForeignKey(Agent, on_delete=models.SET_NULL, null=True)

    input_data = models.JSONField(blank=True, null=True)
    output_data = models.JSONField(blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    started_at = models.DateTimeField(blank=True, null=True)
    ended_at = models.DateTimeField(blank=True, null=True)

    task_id = models.CharField(max_length=255)
    inputs = models.JSONField(default=dict)
    
    def __str__(self):
        return f"Task {self.node_id} for Execution {self.execution.id}"
