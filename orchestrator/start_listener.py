import os
import sys
from pathlib import Path
import django
import time


# -------------------------------------------------------------------
# Setup Django environment (important for standalone scripts)
# -------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from orchestrator.orchestrator import Orchestrator
from orchestrator.models import Execution


def main():
    print("🔄 Orchestrator Listener started...")
    
    # Récupérer la dernière execution
    execution = Execution.objects.last()
    if not execution:
        print("❌ No execution found in database. Start a workflow first.")
        return
    
    print(f"📌 Listening for results for execution #{execution.id}")

    orch = Orchestrator()

    while True:
        result = orch.bus.pop_result()  # blocking wait
        if not result:
            continue

        print(f"🟦 Result received: {result}")
        orch.handle_result(result, execution)


if __name__ == "__main__":
    main()
