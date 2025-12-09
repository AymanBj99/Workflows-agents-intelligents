# worker_phase_9.py
# Worker Phase 9 — appel dynamique aux agents via registry

import os
import sys
import time

# Django setup
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

import django
django.setup()

from orchestrator.message_bus import MessageBus
from orchestrator.models import Task
from django.utils import timezone

from backend.agents.registry import AGENT_REGISTRY
from backend.agents.integration.kafka_response_wait import KafkaResponseWaitAgent


bus = MessageBus()

print("⚡ Worker Phase 9 started... Waiting for tasks.")
print("AGENTS LOADED:", AGENT_REGISTRY.keys())



def mark_task_running(task_uuid):
    try:
        task = Task.objects.get(task_uuid=task_uuid)
        task.state = Task.RUNNING
        task.started_at = timezone.now()
        task.save()
        print(f"🚀 Task {task_uuid} marked RUNNING")
    except Exception as e:
        print(f"❌ Error marking task running:", e)


def run_agent(agent_key, inputs, config):
    # Vérifier agent
    AgentClass = AGENT_REGISTRY.get(agent_key)

    if not AgentClass:
        raise ValueError(f"Unknown agent: '{agent_key}'")

    # Instancier agent avec config du workflow
    agent = AgentClass(config=config or {})

    # Vérification interne
    agent.validate()

    # Exécuter
    return agent.run(inputs)


while True:

    task = bus.pop_task()
    if not task:
        continue

    print("🟦 Received task:", task)

    task_uuid = task["task_uuid"]
    node_id = task["node_id"]
    execution_id = task["execution_id"]

    inputs = task.get("inputs", {})
    agent_key = task.get("agent_key")
    config = task.get("config", {})   # ⭐ important

    # Marquer RUNNING
    mark_task_running(task_uuid)

    try:
        # Exécuter agent réel
        output = run_agent(agent_key, inputs, config)

        result = {
            "task_uuid": task_uuid,
            "execution_id": execution_id,
            "node_id": node_id,
            "status": "COMPLETED",
            "output": output,
        }

        bus.push_result(result)
        print("🟩 Sent result:", result)

    except Exception as e:

        error_result = {
            "task_uuid": task_uuid,
            "execution_id": execution_id,
            "node_id": node_id,
            "status": "FAILED",
            "error": {"msg": str(e)},
        }

        bus.push_result(error_result)
        print("❌ Worker error:", error_result)
