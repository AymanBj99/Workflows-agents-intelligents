import sys
import os

# Ajouter automatiquement le dossier racine du projet au PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from orchestrator.message_bus import MessageBus

bus = MessageBus()

# Test push task
bus.push_task({"task_id": 1})
print("Task pushed ✔")

# Test pop task
task = bus.pop_task()
print("Task popped:", task)

# Test publish event
bus.publish_event({"type": "test_event"})
print("Event published ✔")

# Test push/pop result
bus.push_result({"task_id": 1, "status": "completed"})
result = bus.pop_result()
print("Result popped:", result)
