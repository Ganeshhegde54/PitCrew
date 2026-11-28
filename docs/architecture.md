# PitCrew — Architecture

All ingestion, processing, and routing run on **Condense**. All data is synthetic.

## Pipeline Diagram

```mermaid
flowchart LR
  SIM[Data Simulator<br/>Condense input connector] --> RAW[(tag_telemetry_raw)]
  RAW --> CLEAN[Clean<br/>Condense application]
  CLEAN --> CLN[(tag_telemetry_clean)]
  CLEAN --> REJ[(tag_telemetry_rejected)]
  CLN --> FEAT[Features<br/>rolling per-truck]
  FEAT --> F[(tag_features)]
  F --> SCORE[Risk scoring]
  SCORE --> SC[(tag_scores)]
  SC --> EXP[Explain and rank]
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
| `tag_telemetry_rejected` | Malformed or out-of-range records dropped by Clean |
| `tag_features` | Rolling per-truck feature vectors |
| `tag_scores` | Per-vehicle health and breakdown risk scores |
| `tag_alerts` | Threshold-breach alerts |
| `tag_plan` | Ranked daily service plan for the fleet manager |

## Component Summary

| Component | Description |
|---|---|
| **Data Simulator** | Condense input connector. Produces synthetic commercial vehicle telemetry onto `tag_telemetry_raw`. |
| **Clean** | Condense application. Validates and normalises raw events; routes clean records to `tag_telemetry_clean` and rejects to `tag_telemetry_rejected`. |
| **Features** | Condense application. Computes rolling per-truck metrics from clean telemetry into `tag_features`. |
| **Risk Scoring** | Condense application. Scores each vehicle from feature vectors; writes to `tag_scores`. |
| **Explain and Rank** | Condense application. Derives maintenance reasons, days-to-service estimates, and a ranked fleet plan; writes to `tag_alerts` and `tag_plan`. |
| **API and WebSocket** | Backend service. Consumes `tag_scores`, `tag_alerts`, and `tag_plan`; serves the Dashboard via REST and WebSocket. |
| **Dashboard** | Web UI for the fleet maintenance manager. |

> **Note:** All data is synthetic. No real vehicles are monitored or controlled.
