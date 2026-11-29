"""Scoring and Explain stage Kafka application for PitCrew."""
import json
import logging
import os
import signal
import sys
import time

from confluent_kafka import Consumer, KafkaError, Producer

from scoring_logic import score_truck, build_plan

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("pitcrew.scoring")


def _require_env(name: str) -> str:
    val = os.environ.get(name)
    if not val:
        raise RuntimeError("Required env var {} not set".format(name))
    return val


def _kafka_common_cfg() -> dict:
    return {
        "bootstrap.servers": _require_env("KAFKA_BOOTSTRAP"),
        "security.protocol": os.environ.get("KAFKA_SECURITY_PROTOCOL", "SASL_PLAINTEXT"),
        "sasl.mechanism":    os.environ.get("KAFKA_SASL_MECHANISM", "SCRAM-SHA-512"),
        "sasl.username":     _require_env("KAFKA_USER"),
        "sasl.password":     _require_env("KAFKA_PASSWORD"),
        "retries": 10,
        "reconnect.backoff.ms": 500,
    }


def _delivery_cb(err, msg):
    if err:
        log.error("Delivery error on topic %s: %s", msg.topic(), err)


BAND_RANK = {"ok": 0, "warning": 1, "critical": 2}


def run():
    input_topic    = os.environ.get("INPUT_TOPIC",   "tag_features")
    scores_topic   = os.environ.get("SCORES_TOPIC",  "tag_scores")
    alerts_topic   = os.environ.get("ALERTS_TOPIC",  "tag_alerts")
    plan_topic     = os.environ.get("PLAN_TOPIC",    "tag_plan")
    group_id       = os.environ.get("GROUP_ID",      "tag_scoring_group")
    workshop_slots = int(os.environ.get("WORKSHOP_SLOTS", "2"))
    plan_every_s   = float(os.environ.get("PLAN_EVERY_S", "5"))

    common   = _kafka_common_cfg()
    consumer = Consumer({
        **common,
        "group.id":          group_id,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": True,
    })
    producer = Producer(common)
    consumer.subscribe([input_topic])
    log.info(
        "Scoring stage started. input=%s scores=%s alerts=%s plan=%s",
        input_topic, scores_topic, alerts_topic, plan_topic,
    )

    latest_scores = {}
    latest_bands  = {}
    last_plan_time = time.monotonic()

    running = True

    def _shutdown(sig, frame):
        nonlocal running
        log.info("Shutdown signal received")
        running = False

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT,  _shutdown)

    try:
        while running:
            msg = consumer.poll(timeout=1.0)

            now = time.monotonic()
            if now - last_plan_time >= plan_every_s and latest_scores:
                plan = build_plan(latest_scores, workshop_slots=workshop_slots)
                producer.produce(
                    plan_topic,
                    value=json.dumps(plan).encode(),
                    callback=_delivery_cb,
                )
                producer.poll(0)
                log.info("Plan published with %d trucks", len(plan["plan"]))
                last_plan_time = now

            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                log.error("Consumer error: %s", msg.error())
                continue

            try:
                features = json.loads(msg.value())
            except Exception as exc:
                log.error("JSON parse error: %s", exc)
                continue

            score    = score_truck(features)
            asset_id = score["asset_id"]

            producer.produce(
                scores_topic,
                key=str(asset_id).encode(),
                value=json.dumps(score).encode(),
                callback=_delivery_cb,
            )

            # Alert only when band worsens: ok < warning < critical
            prev_band = latest_bands.get(asset_id)
            new_band  = score["band"]
            if prev_band is not None and BAND_RANK[new_band] > BAND_RANK[prev_band]:
                alert = {
                    "asset_id":    asset_id,
                    "timestamp":   score["timestamp"],
                    "prev_band":   prev_band,
                    "new_band":    new_band,
                    "health_score": score["health_score"],
                    "reasons":     score["reasons"],
                }
                producer.produce(
                    alerts_topic,
                    key=str(asset_id).encode(),
                    value=json.dumps(alert).encode(),
                    callback=_delivery_cb,
                )
                log.warning(
                    "ALERT %s: %s -> %s (score=%.1f)",
                    asset_id, prev_band, new_band, score["health_score"],
                )

            latest_scores[asset_id] = score
            latest_bands[asset_id]  = new_band
            producer.poll(0)
    finally:
        producer.flush()
        consumer.close()
        log.info("Scoring stage stopped")


if __name__ == "__main__":
    run()
