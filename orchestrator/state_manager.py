# orchestrator/state_manager.py

import json
import redis
from django.conf import settings
from django.db import transaction

from orchestrator.models import Execution


class StateManager:

    def __init__(self, execution_id):
        self.execution_id = execution_id

        redis_url = getattr(settings, "REDIS_URL", "redis://localhost:6379/0")
        self.redis = redis.Redis.from_url(redis_url)

        self.redis_key = f"execution:{execution_id}:state"

    # ============================================================
    # GET STATE
    # ============================================================
    def get(self, node_id):
        raw = self.redis.hget(self.redis_key, node_id)
        return json.loads(raw) if raw else None

    # ============================================================
    # SET STATE  (NO LOCK! listener already synchronizes everything)
    # ============================================================
    def set(self, node_id, output):
        # 1) Redis
        self.redis.hset(self.redis_key, node_id, json.dumps(output))

        # 2) Database
        execution = Execution.objects.get(id=self.execution_id)
        execution.context[node_id] = output
        execution.save()

    # ============================================================
    # GET ALL
    # ============================================================
    def get_all(self):
        data = self.redis.hgetall(self.redis_key)
        return {k.decode(): json.loads(v) for k, v in data.items()}

    # ============================================================
    # DEPENDENCIES
    # ============================================================
    def get_dependencies(self, node_id, workflow):
        parents = [edge["source"] for edge in workflow.graph["edges"] if edge["target"] == node_id]

        if not parents:
            return self.execution.context

        result = {}
        for p in parents:
            result[p] = self.get(p)
        return result
