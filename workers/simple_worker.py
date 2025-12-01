# simple_worker.py
# Worker Phase 8 — Version robuste avec gestion des états + task_uuid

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

bus = MessageBus()

print("⚡ Worker Phase 8 started... Waiting for tasks.")


# ===================================================================
# Marquer la tâche comme RUNNING dans la DB
# ===================================================================
def mark_task_running(task_uuid):
    """Met à jour l’état d’une task dans la DB → RUNNING"""
    try:
        task = Task.objects.get(task_uuid=task_uuid)
        task.state = Task.RUNNING
        task.started_at = timezone.now()
        task.save()
        print(f"🚀 Task {task_uuid} marked as RUNNING")
    except Exception as e:
        print(f"❌ Error marking task {task_uuid} as RUNNING:", e)


# ===================================================================
# LOOP PRINCIPAL
# ===================================================================
while True:
    # -------------------------------------------------------------------
    # 1) Récupérer une tâche depuis le bus (BLOCKING)
    # -------------------------------------------------------------------
    task = bus.pop_task()
    if not task:
        continue

    print(f"🟦 Received task: {task}")

    task_uuid = task["task_uuid"]
    node_id = task["node_id"]
    inputs = task.get("inputs", {})
    execution_id = task.get("execution_id")

    # -------------------------------------------------------------------
    # 2) Marquer la tâche comme RUNNING dans la DB
    # -------------------------------------------------------------------
    mark_task_running(task_uuid)

    # -------------------------------------------------------------------
    # 3) Exécution de la tâche
    # -------------------------------------------------------------------
    try:
        time.sleep(1)  # simulate work

        if node_id == "A":
            output = {"msg": "Hello from A"}

        elif node_id == "B":
            output = {"msg": f"B processed: {inputs.get('A', {}).get('msg', '')}"}

        elif node_id == "C":
            output = {"msg": f"C received: {inputs.get('B', {}).get('msg', '')}"}

        else:
            output = {"msg": f"Output for node {node_id}"}

        # -------------------------------------------------------------------
        # 4) Construire le résultat en cas de succès
        # -------------------------------------------------------------------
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
        # -------------------------------------------------------------------
        # 5) Construire le résultat en cas d’erreur
        # -------------------------------------------------------------------
        error_result = {
            "task_uuid": task_uuid,
            "execution_id": execution_id,
            "node_id": node_id,
            "status": "FAILED",
            "error": {"msg": str(e)},
        }

        bus.push_result(error_result)
        print(f"❌ Error in worker. Sent failure result: {error_result}")
