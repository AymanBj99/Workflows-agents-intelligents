import json
import redis

class MessageBus:
    def __init__(self):
        self.redis = redis.Redis(host='localhost', port=6379, db=0)

    def push_task(self, task: dict):
        self.redis.rpush("tasks_queue", json.dumps(task))

    def pop_task(self):
        item = self.redis.blpop("tasks_queue")
        return json.loads(item[1]) if item else None

    def push_result(self, result: dict):
        self.redis.rpush("results_queue", json.dumps(result))

    def pop_result(self):
        item = self.redis.blpop("results_queue")
        return json.loads(item[1]) if item else None

    def publish_event(self, event: dict):
        self.redis.publish("events_channel", json.dumps(event))

    def subscribe_events(self):
        pubsub = self.redis.pubsub()
        pubsub.subscribe("events_channel")
        return pubsub
