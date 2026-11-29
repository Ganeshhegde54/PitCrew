"""PitCrew API -- FastAPI backend for scores, alerts and plan."""
import asyncio
import json
import logging
import os
import sys
import threading
from collections import deque

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("pitcrew.api")

# ---------------------------------------------------------------------------
# In-memory state
# ---------------------------------------------------------------------------
_latest_scores: dict = {}       # asset_id -> score dict
_alerts: deque = deque(maxlen=50)
_latest_plan: dict = {}
_state_lock = threading.Lock()


def apply_score(score: dict) -> None:
    with _state_lock:
        _latest_scores[score["asset_id"]] = score


def apply_alert(alert: dict) -> None:
    with _state_lock:
        _alerts.append(alert)


def apply_plan(plan: dict) -> None:
    with _state_lock:
        _latest_plan.clear()
        _latest_plan.update(plan)


def get_scores() -> list:
    with _state_lock:
        return list(_latest_scores.values())


def get_alerts() -> list:
    with _state_lock:
        return list(_alerts)


def get_plan() -> dict:
    with _state_lock:
        return dict(_latest_plan)


# ---------------------------------------------------------------------------
# WebSocket connection manager
# ---------------------------------------------------------------------------
class _WSManager:
    def __init__(self):
        self._conns: list = []
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self._conns.append(ws)

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            if ws in self._conns:
                self._conns.remove(ws)

    async def broadcast(self, payload: str):
        async with self._lock:
            dead = []
            for ws in self._conns:
                try:
                    await ws.send_text(payload)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self._conns.remove(ws)


_ws_manager = _WSManager()


# ---------------------------------------------------------------------------
# Kafka consumer (background thread)
# ---------------------------------------------------------------------------
def _require_env(name: str) -> str:
    val = os.environ.get(name)
    if not val:
        raise RuntimeError("Required env var {} not set".format(name))
    return val


def _start_kafka_consumer():
    try:
        from confluent_kafka import Consumer, KafkaError
    except ImportError:
        log.warning("confluent-kafka not installed; Kafka consumer disabled")
        return

    def _run():
        common = {
            "bootstrap.servers": _require_env("KAFKA_BOOTSTRAP"),
            "security.protocol": os.environ.get("KAFKA_SECURITY_PROTOCOL", "SASL_PLAINTEXT"),
            "sasl.mechanism":    os.environ.get("KAFKA_SASL_MECHANISM", "SCRAM-SHA-512"),
            "sasl.username":     _require_env("KAFKA_USER"),
            "sasl.password":     _require_env("KAFKA_PASSWORD"),
            "group.id":          os.environ.get("GROUP_ID", "tag_api_group"),
            "auto.offset.reset": "latest",
            "enable.auto.commit": True,
            "retries": 10,
            "reconnect.backoff.ms": 500,
        }
        scores_topic = os.environ.get("SCORES_TOPIC", "tag_scores")
        alerts_topic = os.environ.get("ALERTS_TOPIC", "tag_alerts")
        plan_topic   = os.environ.get("PLAN_TOPIC",   "tag_plan")

        consumer = Consumer(common)
        consumer.subscribe([scores_topic, alerts_topic, plan_topic])
        log.info("API Kafka consumer started: %s %s %s", scores_topic, alerts_topic, plan_topic)

        loop = asyncio.new_event_loop()

        while True:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("Consumer error: %s", msg.error())
                continue
            try:
                payload = json.loads(msg.value())
            except Exception as exc:
                log.error("JSON parse: %s", exc)
                continue

            topic = msg.topic()
            if topic == scores_topic:
                apply_score(payload)
            elif topic == alerts_topic:
                apply_alert(payload)
            elif topic == plan_topic:
                apply_plan(payload)

            update = json.dumps({"topic": topic, "data": payload})
            loop.run_until_complete(_ws_manager.broadcast(update))

    t = threading.Thread(target=_run, daemon=True, name="kafka-consumer")
    t.start()


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="PitCrew API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _startup():
    _start_kafka_consumer()


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/scores")
async def scores():
    return {"scores": get_scores()}


@app.get("/api/alerts")
async def alerts():
    return {"alerts": get_alerts()}


@app.get("/api/plan")
async def plan():
    return {"plan": get_plan()}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await _ws_manager.connect(ws)
    try:
        await ws.send_text(json.dumps({
            "topic": "init",
            "data": {
                "scores": get_scores(),
                "alerts": get_alerts(),
                "plan":   get_plan(),
            },
        }))
        while True:
            await ws.receive_text()  # keep connection alive
    except WebSocketDisconnect:
        pass
    finally:
        await _ws_manager.disconnect(ws)
