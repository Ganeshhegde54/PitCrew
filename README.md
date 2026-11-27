# PitCrew

PitCrew tells a fleet maintenance manager which vehicles to service today, before they break down.

Built by Team **TAG** for the **Configure 2026** hackathon (Condense x Bosch MPS).

## Problem and Target User

- **Target user:** A fleet maintenance manager at a mid-size commercial fleet in India (20 to 200 vehicles) who decides each day which vehicles go to the workshop.
- **Problem:** Fleet managers need a clear, real-time view of vehicle health and upcoming service priorities so they can schedule workshop visits before unexpected breakdowns occur.

## Architecture Overview

```text
Data Simulator -> raw topic -> Clean -> Features -> Risk scoring -> Explain and rank -> output topics (scores, alerts, plan) -> API and WebSocket -> Dashboard
```

Ingestion, processing, transformation, and routing run on **Condense** (managed Kafka).

## Tech Stack

- **Streaming & Pipeline:** Condense (managed Kafka)
- **Data Simulator:** TBD
- **Backend API:** TBD
- **Frontend Dashboard:** TBD

## How to Run

Coming soon

## Data Note

All data is synthetic. No real vehicles are controlled.

## Disclosures

### AI tools used

Google Antigravity was used to generate the initial project scaffold.

### Reused code and assets

None so far

## License

Apache License 2.0 (see [LICENSE](LICENSE)).
