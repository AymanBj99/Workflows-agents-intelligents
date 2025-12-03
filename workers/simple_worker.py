# simple_worker.py
# Worker Phase 9 — appel dynamique aux agents via registry

import os
import sys
import time
import json

# -------------------------------------------------------------------
# Setup Django
# -------------------------------------------------------------------
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

import django
django.setup()

from orchestrator.message_bus import MessageBus
from orchestrator.models import Task
from django.utils import timezone

# 🔥 IMPORT DU REGISTRY D’AGENTS
from backend.agents.registry import AGENT_REGISTRY

bus = MessageBus()

print("⚡ Worker Phase 9 started... Waiting for tasks.")


# ===========================================================
# Marquer la tâche comme RUNNING dans la DB
# ===========================================================
def mark_task_running(task_uuid):
    try:
        task = Task.objects.get(task_uuid=task_uuid)
        task.state = Task.RUNNING
        task.started_at = timezone.now()
        task.save()
        print(f"🚀 Task {task_uuid} marked as RUNNING")
    except Exception as e:
        print(f"❌ Error marking task {task_uuid} as RUNNING:", e)


# ===========================================================
# Fonction pour exécuter un agent via le REGISTRY
# ===========================================================
def run_agent(agent_key, inputs):

    if agent_key not in AGENT_REGISTRY:
        raise ValueError(f"Unknown agent: {agent_key}")

    AgentClass = AGENT_REGISTRY[agent_key]

    # Instance de l’agent
    agent = AgentClass(config={})

    # Validation interne de l’agent
    agent.validate()

    # Exécution
    output = agent.run(inputs)

    return output


# ===========================================================
# LOOP PRINCIPAL
# ===========================================================
while True:

    # 1) Récupération d’une tâche depuis Redis
    task = bus.pop_task()
    if not task:
        continue

    print(f"🟦 Received task: {task}")

    task_uuid = task["task_uuid"]
    node_id = task["node_id"]
    inputs = task.get("inputs", {})
    execution_id = task.get("execution_id")
    agent_key = task.get("agent_key")   # 🔥 IMPORTANT

    # 2) Marquer la task comme RUNNING
    mark_task_running(task_uuid)

    # 3) Exécuter l’agent dynamique
    try:
        time.sleep(0.5)  # simulate latency

        # 🔥 APPEL DE L’AGENT RÉEL
        output = run_agent(agent_key, inputs)

        # 4) Résultat en succès
        result = {
            "task_uuid": task_uuid,
            "execution_id": execution_id,
            "node_id": node_id,
            "status": "COMPLETED",
            "output": output
        }

        bus.push_result(result)
        print(f"🟩 Result sent: {result}")

    except Exception as e:

        # 5) Résultat en échec
        error_result = {
            "task_uuid": task_uuid,
            "execution_id": execution_id,
            "node_id": node_id,
            "status": "FAILED",
            "error": {"msg": str(e)},
        }

        bus.push_result(error_result)
        print(f"❌ Error in worker. Sent failure result: {error_result}")
