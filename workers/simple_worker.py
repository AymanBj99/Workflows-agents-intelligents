# simple_worker.py

# ce fichier est un worker simple qui reçoit des tâches depuis le bus de messages et les exécute
# il envoie les résultats de chaque tâche au bus de messages


import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from orchestrator.message_bus import MessageBus

bus = MessageBus()

print("⚡ Worker started... Waiting for tasks.")

while True:
    task = bus.pop_task()   # BLOCKING
    if not task:
        continue

    print(f"🟦 Received task: {task}")

    node_id = task["node_id"]
    inputs = task["inputs"]

    # --------------------------------------------------------------------
    # EXÉCUTION SIMPLE (tu peux modifier plus tard selon les agents)
    # --------------------------------------------------------------------
    output = {}

    if node_id == "A":
        output = {"msg": "Hello from A"}
    elif node_id == "B":
        output = {"msg": f"B processed: {inputs.get('A', {}).get('msg', '')}"}
    elif node_id == "C":
        output = {"msg": f"C received: {inputs.get('B', {}).get('msg', '')}"}
    else:
        output = {"msg": f"Default output for node {node_id}"}

    time.sleep(1)  # simulate processing

    # --------------------------------------------------------------------
    # ENVOYER LE RÉSULTAT
    # --------------------------------------------------------------------
    result = {
        "task_id": task["task_id"],
        "node_id": node_id,
        "status": "completed",
        "output": output
    }

    bus.push_result(result)

    print(f"🟩 Result sent: {result}")
