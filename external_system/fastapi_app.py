import json
import threading
import time
import os
from typing import Dict, Any

from fastapi import FastAPI
from pydantic import BaseModel

from kafka import KafkaConsumer, KafkaProducer, errors as kafka_errors

app = FastAPI(title="External System Simulator")

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092").split(",")
REQUEST_TOPIC = os.getenv("KAFKA_REQUEST_TOPIC", "prediction_requests")
RESPONSE_TOPIC = os.getenv("KAFKA_RESPONSE_TOPIC", "prediction_responses")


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


def kafka_loop():
    print("[ExternalSystem] Kafka loop initializing...")

    while True:
        try:
            consumer = KafkaConsumer(
                REQUEST_TOPIC,
                bootstrap_servers=KAFKA_BROKER,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
                auto_offset_reset="latest",
                enable_auto_commit=True,
                group_id="external_system_group"
            )

            producer = KafkaProducer(
                bootstrap_servers=KAFKA_BROKER,
                value_serializer=lambda v: json.dumps(v).encode("utf-8")
            )

            print(f"[ExternalSystem] Connected to Kafka. Listening on '{REQUEST_TOPIC}'...")
            break

        except kafka_errors.NoBrokersAvailable:
            print("[ExternalSystem] Kafka not available yet. Retrying in 3 seconds...")
            time.sleep(3)

        except Exception as e:
            print(f"[ExternalSystem] ERROR during Kafka init: {e}")
            time.sleep(3)

    # Main loop
    for msg in consumer:
        try:
            data = msg.value
            print(f"[ExternalSystem] Received: {data}")

            processed = data.get("text", "")[::-1]
            correlation_id = data.get("correlation_id")

            response = {
                "correlation_id": correlation_id,
                "processed": processed,
                "source": "external_system_kafka"
            }

            producer.send(RESPONSE_TOPIC, response)
            producer.flush()

            print(f"[ExternalSystem] Sent response: {response}")

        except Exception as e:
            print(f"[ExternalSystem] ERROR while processing message: {e}")
            continue


@app.on_event("startup")
def start_kafka_thread():
    print("[ExternalSystem] Starting background Kafka thread...")
    thread = threading.Thread(target=kafka_loop, daemon=True)
    thread.start()
    print("[ExternalSystem] Background Kafka loop started.")
