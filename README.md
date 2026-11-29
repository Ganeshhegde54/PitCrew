# PitCrew

PitCrew tells a fleet maintenance manager which vehicles to service today, before they break down.

Built by **Team TAG** for the **Configure 2026** hackathon (Condense x Bosch MPS).

---

## Problem and target user

Indian commercial fleets often service vehicles reactively -- after a breakdown -- or on fixed
calendar schedules that ignore actual vehicle condition. The target user is a **maintenance manager
at a mid-size fleet of 20-200 vehicles in India** who must decide each morning which trucks go to
the workshop. PitCrew gives that manager a ranked, real-time service plan backed by live telemetry.

---

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for the full Mermaid diagram.

```
Data Simulator -> tag_telemetry_raw -> Clean -> tag_telemetry_clean / tag_telemetry_rejected
  -> Features -> tag_features
  -> Risk Scoring -> tag_scores
  -> Explain and Rank -> tag_alerts, tag_plan
  -> API + WebSocket -> Dashboard
```

Ingestion, processing, and routing run on **Condense** (managed Kafka).

---

## Pipeline stages

| Stage | Folder | Description |
|---|---|---|
| Clean | `pipeline/clean/` | Validates and flattens raw telemetry; rejects bad records |
| Features | `pipeline/features/` | Rolling per-truck averages and trend slopes (window = 10) |
| Scoring | `pipeline/scoring/` | Rule-based health scores, band classification, ranked plan |
| API | `api/` | FastAPI backend; serves REST and WebSocket to the dashboard |
| Dashboard | `dashboard/` | Single-page HTML/CSS/JS; no build step |

Each pipeline stage has a logic file with built-in tests:

```bash
python pipeline/clean/clean_logic.py
python pipeline/features/features_logic.py
python pipeline/scoring/scoring_logic.py
python api/state_test.py
```

---

## How to run

> Configuration comes from environment variables. **Never comApache License 2.0 (see LICENSE)
> Copy `.env.example`, fill in the values, and load with your preferred method.

Required environment variables (see `.env.example`):

```
KAFKA_BOOTSTRAP=      # Condense broker address
KAFKA_USER=           # SASL username
KAFKA_PASSWORD=       # SASL password
```

Optional (with defaults):

```
KAFKA_SECURITY_PROTOCOL=SASL_PLAINTEXT
KAFKA_SASL_MECHANISM=SCRAM-SHA-512
INPUT_TOPIC=tag_telemetry_raw
OUTPUT_TOPIC=tag_telemetry_clean
REJECT_TOPIC=tag_telemetry_rejected
GROUP_ID=tag_clean_group
SCORES_TOPIC=tag_scores
ALERTS_TOPIC=tag_alerts
PLAN_TOPIC=tag_plan
WORKSHOP_SLOTS=2
PLAN_EVERY_S=5
```

### Run each stage locally (requires Kafka env vars)

```bash
cd pipeline/clean    && pip install -r requirements.txt && python main.py
cd pipeline/features && pip install -r requirements.txt && python main.py
cd pipeline/scoring  && pip install -r requirements.txt && python main.py
cd api               && pip install -r requirements.txt && uvicorn main:app --port 8000
```

### Run with Docker

```bash
docker build -t pitcrew-clean    pipeline/clean/
docker build -t pitcrew-features pipeline/features/
docker build -t pitcrew-scoring  pipeline/scoring/
docker build -t pitcrew-api      api/
```

Pass all required env vars with `--env-file your.env` or `-e KEY=VALUE`.

### Dashboard

Open `dashboard/index.html` in a browser. Edit the `API_BASE` constant at the top of the file
if the API is not running on `http://localhost:8000`.

---

## Demo scenario

1. Start the Condense Data Simulator connector (type: Vehicle Health And Predictive Maintenance,
   interval 2000 ms, output topic `tag_telemetry_raw`, 5 trucks TRUCK_001-TRUCK_005).
2. Start Clean, Features, and Scoring stages.
3. Start the API: `uvicorn main:app --port 8000`
4. Open `dashboard/index.html` in a browser.
5. Within a few seconds the dashboard shows the ranked workshop plan and health scores for all 5 trucks.
6. When a truck's band worsens, an alert appears in the alert list and the card colour changes.

---

## Honest liApache License 2.0 (see LICENSE)

- **Synthetic data only.** No real vehicles are connected or controlled.
- **Rule-based thresholds** are starting assumptions chosen for plausibility. They are not
  calibrated against real failure data.
- **`days_to_service_est` is a heuristic** (a lookup table on health score). It is not a trained
  prediction model and should not be treated as a precise forecast.
- **In-memory state** in the API and scoring stages resets on restart. There is no persistent store.
- **5 trucks** in the simulator. The pipeline is not load-tested beyond demo scale.
- **No authentication** on the API. Add auth before any production use.

---

## Scale-up notes

- For small fleets: OBD-II dongles (e.g. ELM327-based) can stream real CAN/OBD data to the pipeline.
- For OEM integrations: telematics APIs (OEM warranty analytics platforms) can replace the simulator.
- Scoring thresholds and the feature set should be calibrated against real breakdown records before
  production use.

---

## AI tools used

- **Claude by Anthropic** -- planning and code assistance during development.
- **Google Antigravity** -- scaffolding and code generation.
- All code was reviewed and tested by the team.

---

## Reused code and assets

None.

---

## Data note

All data is synthetic. No real vehicles are monitored or controlled.

---

## License

Apache License 2.0 (see LICENSE)

## AI tools used
Claude (Anthropic) for planning, architecture, code review and the dashboard design. Google Antigravity (Gemini) for scaffolding parts of the pipeline stages and API. All code was reviewed and tested by the team.

## What ran where
The Condense Data Simulator and Kafka broker carry all topics. Clean, Features and Scoring are published as Condense Transform applications (v1.0.0, public images on GHCR). [If true: the Transform deployments stayed on Loading with "no pods found", so the demo ran the same stages locally against the same Condense topics.]

## Limitations
Scoring thresholds are starting assumptions, not validated on real fleet data. Days-to-service is a rule-based estimate, not a trained prediction. Input data is simulated.

## Jury access
[Add the workspace access method once the organizers tell you. Never put passwords here.]

No credentials are stored in this repository.

## AI tools used
Claude (Anthropic) for planning, architecture, code review and the dashboard design. Google Antigravity (Gemini) for scaffolding parts of the pipeline stages and API. All code was reviewed and tested by the team.

## What ran where
The Condense Data Simulator and Kafka broker carry all topics. Clean, Features and Scoring are published as Condense Transform applications (v1.0.0, public images on GHCR). [If true: the Transform deployments stayed on Loading with "no pods found", so the demo ran the same stages locally against the same Condense topics.]

## Limitations
Scoring thresholds are starting assumptions, not validated on real fleet data. Days-to-service is a rule-based estimate, not a trained prediction. Input data is simulated.

## Jury access
[Add the workspace access method once the organizers tell you. Never put passwords here.]

No credentials are stored in this repository.
