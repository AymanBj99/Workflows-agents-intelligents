#tester l'envoie d'une task depuis un script python
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from orchestrator.message_bus import MessageBus

bus = MessageBus()

bus.push_task({
    "task_id": 99,
    "payload": "Testing pipeline"
})

print("Task sent! ✔")
