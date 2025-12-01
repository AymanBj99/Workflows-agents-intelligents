import os
import sys
from pathlib import Path
import django
import redis
import json
import time

from django.db import transaction
from django.utils import timezone
from django.conf import settings

# -------------------------------------------------------------------
# Django setup
# -------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from orchestrator.orchestrator import Orchestrator
from orchestrator.models import Execution, Task


# -------------------------------------------------------------------
# Redis client
# -------------------------------------------------------------------
redis_client = redis.Redis.from_url(settings.REDIS_URL)

def acquire_execution_lock(execution_id):
    lock_name = f"execution:{execution_id}:lock"
    lock = redis_client.lock(lock_name)
    lock.acquire(blocking=True)
    return lock


def main():
    print("🔄 Orchestrator Listener started...")
    print("📌 Waiting for results from ANY execution...")

    orch = Orchestrator()

    # Listener global — ne choisit PAS une exécution ici
    while True:

        raw = orch.bus.pop_result()
        if not raw:
            continue

        print("🟦 RAW RESULT =", raw)

        # Le résultat est déjà un dict
        result = raw

        # Lire l'exécution ciblée par le worker
        execution_id = result.get("execution_id")
        task_uuid = result.get("task_uuid")
        status = result.get("status", "").upper()

        if not execution_id:
            print("❌ Missing execution_id in result")
            continue

        # Charger l'exécution ciblée
        try:
            execution = Execution.objects.get(id=execution_id)
        except Execution.DoesNotExist:
            print(f"❌ Execution {execution_id} does not exist")
            continue

        # Lock par exécution
        lock = acquire_execution_lock(execution_id)

        try:
            # --- Task update ---
            with transaction.atomic():
                try:
                    task = Task.objects.get(task_uuid=task_uuid)
                except Task.DoesNotExist:
                    print(f"⚠ Unknown task_uuid {task_uuid}")
                    continue

                if status == "COMPLETED":
                    task.state = Task.COMPLETED
                    task.output = result.get("output")
                    task.finished_at = timezone.now()
                    task.save()
                    print(f"✅ Task {task.node_id} COMPLETED.")

                elif status == "FAILED":
                    task.state = Task.FAILED
                    task.error = result.get("error")
                    task.finished_at = timezone.now()
                    task.save()

                    execution.state = Execution.FAILED
                    execution.finished_at = timezone.now()
                    execution.save()

                    print("🚨 WORKFLOW FAILED.")
                    continue

                # Ensure execution is running
                if execution.state == Execution.PENDING:
                    execution.state = Execution.RUNNING
                    execution.started_at = timezone.now()
                    execution.save()

            # --- Delegate to orchestrator ---
            orch.handle_result(result, execution)

            # --- Check global completion ---
            remaining = Task.objects.filter(
                execution=execution,
                state__in=[Task.PENDING, Task.RUNNING]
            ).exists()

            if not remaining and execution.state != Execution.FAILED:
                execution.state = Execution.COMPLETED
                execution.finished_at = timezone.now()
                execution.save()
                print(f"🎉 WORKFLOW #{execution_id} COMPLETED!")

        finally:
            lock.release()


if __name__ == "__main__":
    main()
