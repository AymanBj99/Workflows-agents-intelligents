import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from orchestrator.message_bus import MessageBus

bus = MessageBus()

print("🔄 Clearing tasks_queue...")
while True:
    item = bus.redis.lpop("tasks_queue")
    if not item:
        break

print("🔄 Clearing results_queue...")
while True:
    item = bus.redis.lpop("results_queue")
    if not item:
        break

print("✅ Queues cleared successfully!")
