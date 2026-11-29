# Simulator -- Condense Data Simulator Connector

This folder documents the **Condense "Data Simulator"** input connector configuration for PitCrew.

## Connector settings

| Setting | Value |
|---|---|
| Connector type | Vehicle Health And Predictive Maintenance |
| Output topic | `tag_telemetry_raw` |
| Interval | 2000 ms |
| Vehicles simulated | 5 (TRUCK_001 ... TRUCK_005) |

## Notes

- All generated data is synthetic. No real vehicles are connected.
- Do not commit host addresses, usernames, or passwords to this repository.
- Kafka credentials are provided at runtime via environment variables (`KAFKA_BOOTSTRAP`, `KAFKA_USER`, `KAFKA_PASSWORD`).
