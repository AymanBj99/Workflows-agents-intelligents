import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from orchestrator.message_bus import MessageBus

bus = MessageBus()

task = bus.pop_task()
print(task)
