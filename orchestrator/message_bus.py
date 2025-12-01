import json
import time
import redis
from django.conf import settings


class MessageBus:

    TASKS_QUEUE = "tasks_queue"
    RESULTS_QUEUE = "results_queue"
    DELAYED_TASKS = "delayed_tasks"
    EVENTS_CHANNEL = "events_channel"

    def __init__(self):
        # Lecture depuis settings.py
        redis_url = getattr(settings, "REDIS_URL", "redis://localhost:6379/0")
        self.redis = redis.Redis.from_url(redis_url)

    # ============================================================
    # PUSH TASK
    # ============================================================
    def push_task(self, task: dict):
        """Envoie une task immédiatement"""
        self.redis.rpush(self.TASKS_QUEUE, json.dumps(task))

    # ============================================================
    # POP TASK (BLOCKING)
    # ============================================================
    def pop_task(self):
        """Écoute en mode BLPOP (blocking)"""
        try:
            item = self.redis.blpop(self.TASKS_QUEUE)
            return json.loads(item[1]) if item else None
        except Exception as e:
            print("❌ Redis error (pop_task):", e)
            time.sleep(1)
            return None

    # ============================================================
    # PUSH RESULT
    # ============================================================
    def push_result(self, result: dict):
        """Envoie un résultat vers le listener"""
        self.redis.rpush(self.RESULTS_QUEUE, json.dumps(result))

    # ============================================================
    # POP RESULT
    # ============================================================
    def pop_result(self):
        """Lecture bloquante sur la queue des résultats"""
        try:
            item = self.redis.blpop(self.RESULTS_QUEUE)
            return json.loads(item[1]) if item else None
        except Exception as e:
            print("❌ Redis error (pop_result):", e)
            time.sleep(1)
            return None

    # ============================================================
    # DELAYED TASKS (support Phase 7 → retry avec backoff)
    # ============================================================
    def push_delayed_task(self, task: dict, execute_at_timestamp: float):
        """
        Envoie une task dans une sorted set dont la clé = timestamp d'exécution.
        Le listener/worker peut ensuite scanner cette set.
        """
        self.redis.zadd(self.DELAYED_TASKS, {json.dumps(task): execute_at_timestamp})

    def pop_ready_delayed_tasks(self):
        """
        Retourne toutes les tasks dont la date est <= now.
        """
        now = time.time()
        tasks = self.redis.zrangebyscore(self.DELAYED_TASKS, 0, now)
        if tasks:
            # Delete them after reading
            self.redis.zremrangebyscore(self.DELAYED_TASKS, 0, now)
            return [json.loads(t) for t in tasks]
        return []

    # ============================================================
    # EVENTS (pub/sub)
    # ============================================================
    def publish_event(self, event: dict):
        """Broadcast évents to subscribers"""
        self.redis.publish(self.EVENTS_CHANNEL, json.dumps(event))

    def subscribe_events(self):
        pubsub = self.redis.pubsub()
        pubsub.subscribe(self.EVENTS_CHANNEL)
        return pubsub
