"""Clean stage Kafka application for PitCrew."""
import json
import logging
import os
import signal
import sys

from confluent_kafka import Consumer, KafkaError, Producer

from clean_logic import clean

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("pitcrew.clean")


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
    input_topic  = os.environ.get("INPUT_TOPIC",  "tag_telemetry_raw")
    output_topic = os.environ.get("OUTPUT_TOPIC", "tag_telemetry_clean")
    reject_topic = os.environ.get("REJECT_TOPIC", "tag_telemetry_rejected")
    group_id     = os.environ.get("GROUP_ID",     "tag_clean_group")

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
        "Clean stage started. input=%s output=%s reject=%s group=%s",
        input_topic, output_topic, reject_topic, group_id,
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

            raw = msg.value()
            flat, reason = clean(raw)

            if flat is not None:
                producer.produce(
                    output_topic,
                    key=str(flat["asset_id"]).encode(),
                    value=json.dumps(flat).encode(),
                    callback=_delivery_cb,
                )
            else:
                payload = json.dumps({"reason": reason, "raw": raw.decode(errors="replace")})
                producer.produce(
                    reject_topic,
                    value=payload.encode(),
                    callback=_delivery_cb,
                )

            producer.poll(0)
    finally:
        producer.flush()
        consumer.close()
        log.info("Clean stage stopped")


if __name__ == "__main__":
    run()
