# Deploying PitCrew on Condense

All pipeline stages run on Condense. Ingestion uses the built-in Data Simulator
connector (type: Vehicle Health And Predictive Maintenance, interval 2000 ms,
output topic tag_telemetry_raw).

## Topics (all start with the team prefix tag_)
tag_telemetry_raw, tag_telemetry_clean, tag_telemetry_rejected, tag_features,
tag_scores, tag_alerts, tag_plan

## Stages
Clean -> Features -> Scoring, each published as a Condense Transform application.

## How each stage was deployed
1. Images are built by GitHub Actions and pushed to
   ghcr.io/ganeshhegde54/pitcrew-<stage>:1.0.0 (public).
2. In Condense: Applications > Create Application (Python), add the variables
   KAFKA_BOOTSTRAP, KAFKA_USER, KAFKA_PASSWORD, KAFKA_SECURITY_PROTOCOL,
   KAFKA_SASL_MECHANISM. Place main.py, <stage>_logic.py and a Dockerfile in the workspace.
3. The workspace Dockerfile starts from the prebuilt image, because the Condense
   builder could not reliably reach PyPI:
     FROM ghcr.io/ganeshhegde54/pitcrew-<stage>:1.0.0
     CMD ["python", "-u", "main.py"]
4. Publish as Transform, then Deploy with the broker details.

## Broker settings found by testing
Security protocol SASL_PLAINTEXT and mechanism SCRAM-SHA-512 (SASL_SSL and PLAIN were rejected).

No credentials are stored in this repository.
