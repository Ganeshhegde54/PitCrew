# PitCrew -- Architecture

All ingestion, processing, and routing run on **Condense** (managed Kafka). All data is synthetic.

## Pipeline Diagram

```mermaid
flowchart LR
  SIM[Data Simulator<br/>Condense input connector] --> RAW[(tag_telemetry_raw)]
  RAW --> CLEAN[Clean<br/>Condense application]
  CLEAN --> CLN[(tag_telemetry_clean)]
  CLEAN --> REJ[(tag_telemetry_rejected)]
  CLN --> FEAT[Features<br/>rolling per-truck]
  FEAT --> F[(tag_features)]
  F --> SCORE[Risk Scoring<br/>Condense application]
  SCORE --> SC[(tag_scores)]
  SC --> EXP[Explain and Rank<br/>Condense application]
  EXP --> AL[(tag_alerts)]
  EXP --> PL[(tag_plan)]
  SC --> API[API and WebSocket]
  AL --> API
  PL --> API
  API --> DASH[Dashboard]
```

## Topics

| Topic | Description |
|---|---|
| `tag_telemetry_raw` | Raw synthetic telemetry from the Data Simulator |
| `tag_telemetry_clean` | Validated and normalised telemetry |
| `tag_telemetry_rejected` | Malformed or out-of-range records |
| `tag_features` | Rolling per-truck feature vectors |
| `tag_scores` | Per-vehicle health and breakdown risk scores |
| `tag_alerts` | Threshold-breach alerts (emitted only on band change) |
| `tag_plan` | Ranked daily service plan |

## Component Summary

| Component | Description |
|---|---|
| **Data Simulator** | Condense input connector. Produces synthetic telemetry onto `tag_telemetry_raw`. |
| **Clean** | Condense application. Validates and normalises raw events; routes clean records to `tag_telemetry_clean` and rejects to `tag_telemetry_rejected`. |
| **Features** | Condense application. Computes rolling per-truck metrics from clean telemetry. |
| **Risk Scoring** | Condense application. Scores each vehicle from feature vectors; writes to `tag_scores`. |
| **Explain and Rank** | Condense application. Derives maintenance reasons and a ranked fleet plan; writes to `tag_alerts` and `tag_plan`. |
| **API and WebSocket** | Backend service. Consumes output topics and serves the Dashboard. |
| **Dashboard** | Web UI for the fleet maintenance manager. |

> **Note:** All data is synthetic. No real vehicles are monitored or controlled.
