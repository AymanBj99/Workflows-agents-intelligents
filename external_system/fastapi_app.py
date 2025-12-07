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
# CONFIGURATION (alignée sur ton Producer & WaitAgent)
# ---------------------------------------------------------------------
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")

REQUEST_TOPIC = os.getenv("KAFKA_REQUEST_TOPIC", "prediction_requests")
RESPONSE_TOPIC = os.getenv("KAFKA_RESPONSE_TOPIC", "prediction_responses")

# ---------------------------------------------------------------------
# API simple pour vérifier que le système tourne
# ---------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok", "service": "external_system"}


class PredictPayload(BaseModel):
    text: str
    correlation_id: str | None = None


@app.post("/predict")
def predict(payload: PredictPayload):
    """
    Test HTTP direct (pas via Kafka).
    """
    processed = payload.text.upper()
    return {
        "correlation_id": payload.correlation_id,
        "processed": processed,
        "source": "external_system_http"
    }


# ---------------------------------------------------------------------
# Système externe Kafka : lit le topic request et renvoie dans responses
# ---------------------------------------------------------------------
def kafka_loop():
    consumer = KafkaConsumer(
        REQUEST_TOPIC,
        bootstrap_servers=[KAFKA_BROKER],
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="latest",
        enable_auto_commit=True,
        group_id="external_system_group"
    )

    producer = KafkaProducer(
        bootstrap_servers=[KAFKA_BROKER],
        value_serializer=lambda v: json.dumps(v).encode("utf-8")
    )

    print(f"[ExternalSystem] Listening on topic '{REQUEST_TOPIC}' ...")

    for msg in consumer:
        data = msg.value
        correlation_id = data.get("correlation_id")

        print(f"[ExternalSystem] Received: {data}")

        # Simuler un traitement IA
        text = data.get("text", "")
        processed = text[::-1]  # reverse string (juste pour démonstration)

        response: Dict[str, Any] = {
            "correlation_id": correlation_id,
            "processed": processed,
            "source": "external_system_kafka"
        }

        producer.send(RESPONSE_TOPIC, response)
        producer.flush()

        print(f"[ExternalSystem] Sent response: {response}")


@app.on_event("startup")
def start_kafka_thread():
    thread = threading.Thread(target=kafka_loop, daemon=True)
    thread.start()
    print("[ExternalSystem] Background Kafka loop started.")
