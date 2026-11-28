# PitCrew — Architecture

## Overview

PitCrew is a real-time vehicle health monitoring and predictive maintenance system for mid-size commercial fleets in India (20–200 vehicles). The full data pipeline — ingestion, processing, transformation, and routing — runs on **Condense** (managed Kafka).

---

## Pipeline Diagram

```mermaid
flowchart LR
    SIM["Data Simulator\n(synthetic telemetry)"]
    RAW[("raw topic\nper-vehicle events")]
    CLEAN["Clean\nCondense transform\nvalidate + normalize"]
    FEAT["Features\nCondense transform\nrolling per-vehicle metrics"]
    SCORE["Risk Scoring\nCondense transform\nhealth + breakdown risk"]
    EXPLAIN["Explain & Rank\nCondense transform\nreasons, days-to-service, ranking"]
    OUT_S[("scores topic")]
    OUT_A[("alerts topic")]
    OUT_P[("plan topic")]
    API["Backend API\nREST + WebSocket"]
    DASH["Dashboard\nFleet Manager UI"]

    SIM --> RAW
    RAW --> CLEAN
    CLEAN --> FEAT
    FEAT --> SCORE
    SCORE --> EXPLAIN
    EXPLAIN --> OUT_S
    EXPLAIN --> OUT_A
    EXPLAIN --> OUT_P
    OUT_S --> API
    OUT_A --> API
    OUT_P --> API
    API --> DASH
```

---

## Component Descriptions

| Component | Location | Description |
|---|---|---|
| **Data Simulator** | `simulator/` | Synthetic commercial vehicle telemetry producer. Publishes raw events to the raw Kafka topic. All data is synthetic — no real vehicles are controlled. |
| **Clean** | `pipeline/clean/` | Condense transform. Validates and normalises incoming raw telemetry. Drops malformed records and standardises field types before downstream processing. |
| **Features** | `pipeline/features/` | Condense transform. Computes rolling, time-windowed per-vehicle metrics (e.g. engine temperature trends, RPM distributions, idle time). |
| **Risk Scoring** | `pipeline/scoring/` | Condense transform. Evaluates feature vectors to assign a breakdown risk score and health index to each vehicle. |
| **Explain & Rank** | `pipeline/explain/` | Condense transform. Generates human-readable maintenance reasons, estimated days-to-service, and a daily ranked fleet priority list. |
| **Output Topics** | Condense | Three Kafka topics: `scores` (per-vehicle risk), `alerts` (threshold breaches), `plan` (ranked daily service plan). |
| **Backend API** | `api/` | Consumes output topics and exposes REST and WebSocket endpoints to the dashboard. |
| **Dashboard** | `dashboard/` | Web UI for the fleet maintenance manager. Shows daily service recommendations, vehicle rankings, and real-time alerts. |

---

## Data Flow Summary

1. The **Data Simulator** emits synthetic vehicle telemetry events onto the raw Kafka topic.
2. **Clean** validates and normalises each event.
3. **Features** aggregates cleaned events into rolling per-vehicle feature windows.
4. **Risk Scoring** scores each vehicle using the computed features.
5. **Explain & Rank** attaches maintenance reasons, days-to-service estimates, and ranks the full fleet.
6. Results are written to three output topics: `scores`, `alerts`, and `plan`.
7. The **Backend API** consumes these topics and serves the **Dashboard** via REST and WebSocket.

---

> **Note:** All data is synthetic. No real vehicles are monitored or controlled.
