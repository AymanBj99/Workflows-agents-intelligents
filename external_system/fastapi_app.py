import json
import time
import threading
import os
from typing import Dict, Any

from fastapi import FastAPI
from pydantic import BaseModel

from kafka import KafkaConsumer, KafkaProducer

app = FastAPI(title="External System Simulator")

# ---------------------------------------------------------------------
# CONFIGURATION : accepte 1 ou plusieurs brokers séparés par virgule
# ---------------------------------------------------------------------
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka_broker1:9092").split(",")

REQUEST_TOPIC = os.getenv("KAFKA_REQUEST_TOPIC", "prediction_requests")
RESPONSE_TOPIC = os.getenv("KAFKA_RESPONSE_TOPIC", "prediction_responses")

# ---------------------------------------------------------------------
# API simple de santé
# ---------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok", "service": "external_system"}


class PredictPayload(BaseModel):
    text: str
    correlation_id: str | None = None


@app.post("/predict")
def predict(payload: PredictPayload):
    processed = payload.text.upper()
    return {
        "correlation_id": payload.correlation_id,
        "processed": processed,
        "source": "external_system_http"
    }


# ---------------------------------------------------------------------
# KAFKA LOOP
# ---------------------------------------------------------------------
def kafka_loop():
    consumer = KafkaConsumer(
        REQUEST_TOPIC,
        bootstrap_servers=KAFKA_BROKER,   # ✅ Correct
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="latest",
        enable_auto_commit=True,
        group_id="external_system_group",
    )

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BROKER,   # ✅ Correct
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )

    print(f"[ExternalSystem] Listening on topic '{REQUEST_TOPIC}' ...")

    for msg in consumer:
        data = msg.value
        correlation_id = data.get("correlation_id")

        print(f"[ExternalSystem] Received: {data}")

        processed = data.get("text", "")[::-1]

        response: Dict[str, Any] = {
            "correlation_id": correlation_id,
            "processed": processed,
            "source": "external_system_kafka",
        }

        producer.send(RESPONSE_TOPIC, response)
        producer.flush()

        print(f"[ExternalSystem] Sent response: {response}")


@app.on_event("startup")
def start_kafka_thread():
    thread = threading.Thread(target=kafka_loop, daemon=True)
    thread.start()
    print("[ExternalSystem] Background Kafka loop started.")
