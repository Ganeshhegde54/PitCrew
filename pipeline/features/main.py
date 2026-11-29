"""Features stage Kafka application for PitCrew."""
import json
import logging
import os
import signal
import sys

from confluent_kafka import Consumer, KafkaError, Producer

from features_logic import compute_features

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("pitcrew.features")


def _require_env(name: str) -> str:
    val = os.environ.get(name)
    if not val:
        raise RuntimeError("Required environment variable {} is not set".format(name))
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


def run():
    input_topic  = os.environ.get("INPUT_TOPIC",  "tag_telemetry_clean")
    output_topic = os.environ.get("OUTPUT_TOPIC", "tag_features")
    group_id     = os.environ.get("GROUP_ID",     "tag_features_group")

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
        "Features stage started. input=%s output=%s group=%s",
        input_topic, output_topic, group_id,
    )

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
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                log.error("Consumer error: %s", msg.error())
                continue

            try:
                flat = json.loads(msg.value())
            except Exception as exc:
                log.error("JSON parse error: %s", exc)
                continue

            features = compute_features(flat)
            producer.produce(
                output_topic,
                key=str(features["asset_id"]).encode(),
                value=json.dumps(features).encode(),
                callback=_delivery_cb,
            )
            producer.poll(0)
    finally:
        producer.flush()
        consumer.close()
        log.info("Features stage stopped")


if __name__ == "__main__":
    run()
