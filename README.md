## Outbreak Shield AI: Protecting seniors against infections outbreak

Outbreak Shield AI is an end-to-end, real-time infection surveillance and care-gap detection platform tailored for nursing homes and long-term care facilities. It ingests HL7 v2 messages, converts them to FHIR-aligned resources, persists analytic signals, detects outbreaks using an ML anomaly detector, identifies care gaps with an LLM, and renders an enterprise-grade live dashboard with WebSocket updates.

### Highlights
- Real-time HL7 v2 ingestion (ADT/ORU), normalization to FHIR-aligned objects
- SQLite analytics store with auto-seeding of demo data (~1K events)
- ML-driven outbreak detection (IsolationForest) + rule scaffolding
- LLM-driven care gap analysis (OpenAI API; lightweight, native SDK)
- WebSocket broadcast → live Streamlit dashboard with rich visuals
- State-level geospatial view, risk heat, facility hotspots & triage

---

## Repository Structure

```
.
├── ai/
│   ├── outbreak_detector.py      # Loads and runs IsolationForest for anomalies
│   ├── train_outbreak_model.py   # Train + save IsolationForest model
│   └── care_gap_analyzer.py      # LLM-based care gap reasoning using OpenAI SDK
├── core/
│   ├── config.py                 # DATABASE_URL, FHIR_SERVER_URL, facility config, OPENAI_API_KEY
│   ├── fhir_sender.py            # FHIR REST interactions (create/update)
│   ├── hl7_parser.py             # HL7 v2 → FHIR-aligned Patient/Observation
│   ├── websocket_manager.py      # WebSocket broadcast hub
│   └── db_writer.py              # Analytics writes to SQLite (infection_events)
├── dashboard/
│   ├── app.py                    # Streamlit front-end (real-time, rich visuals)
│   └── style.css                 # Custom CSS (glassmorphism, gradients, badges)
├── data/
│   ├── sample_adt.hl7
│   └── sample_oru.hl7
├── main.py                       # FastAPI app (HL7 endpoint, WS endpoint)
├── requirements.txt
└── README.md
```

---

## Architecture Overview

- Ingestion (FastAPI)
  - Endpoint: `POST /api/v1/hl7` (Content-Type: `text/plain`) accepts raw HL7 v2 messages (e.g., `ADT^A01`, `ORU^R01`).
  - HL7 parsing: `core/hl7_parser.py` (python-hl7) → FHIR-aligned `Patient`, `Observation` objects.
  - Persistence: `core/db_writer.py` writes positive infection events to `infection_events` (SQLite).
  - FHIR (optional): `core/fhir_sender.py` attempts RESTful send to a FHIR server.
  - AI trigger: `ai/outbreak_detector.py` is invoked for each positive `Observation`.

- AI
  - Outbreak detection: Pre-trained `IsolationForest` on daily counts; raises alert for anomalous spikes.
  - Care gaps: `ai/care_gap_analyzer.py` (OpenAI) inspects diagnosis/context and yields structured gaps + recommendations.

- Realtime updates
  - `core/websocket_manager.py` maintains WS clients.
  - Alerts broadcast structured JSON payloads to `/ws` subscribers.

- Dashboard (Streamlit)
  - Live WS listener thread updates KPIs and cards with no refresh.
  - Charts: trend (7-day MA), treemap, facility leaderboard, geographic spread, age breakdown.
  - Triage: care-gap queue table; hotspot cards with risk color coding.

---

## Data Model (Analytics)

SQLite database file: `infection_analytics.db` (auto-created).

Table: `infection_events`
- `id` INTEGER (PK)
- `facility_id` TEXT
- `patient_id` TEXT
- `infection_code` TEXT (e.g., LOINC)
- `infection_name` TEXT
- `event_timestamp` DATETIME (default to current time when inserted)

Notes:
- The dashboard seeds ~1,000 events automatically if table is empty (for demo richness).
- During ingestion, only positive results are logged for analytics.

---

## HL7 → FHIR Mapping (Key Points)

Supported HL7 v2 messages (scope):
- `ADT^A01` → FHIR `Patient` (identifier, name)
- `ORU^R01` → FHIR `Observation` (status mapped from OBX-11, code from OBX-3, value from OBX-5, subject from PID-3)

Facility mapping:
- HL7 facility/location often lives in PV1-3 (Assigned Patient Location) or MSH-4/EVN-7. 
- Canonical FHIR mapping recommended for production:
  - Create an `Organization` for the facility (`Organization.identifier` ← `facility_id`).
  - Link via `Encounter.serviceProvider` → `Organization` and `Observation.encounter` → `Encounter`.
  - Use `Location` for building/unit/room (if available), managed by the `Organization`.

Current project stores `facility_id` directly in `infection_events` for analytics simplicity.

---

## Prerequisites

- Python 3.11+ recommended
- macOS/Linux/Windows

OpenAI (optional, for LLM care gaps):
- Obtain an API key and set `OPENAI_API_KEY` environment variable

---

## Installation & Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt
```

Set environment (optional FHIR + LLM):
```bash
export OPENAI_API_KEY="sk-..."              # required for care-gap LLM
export FHIR_SERVER_URL="http://localhost:8080/fhir"  # optional
export DATABASE_URL="sqlite:///infection_analytics.db"  # default
```

---

## Running the System

### 1) Start the API (FastAPI + WS)
```bash
uvicorn main:app --reload
```
- HL7 endpoint: `POST http://127.0.0.1:8000/api/v1/hl7`
- WebSocket endpoint: `ws://127.0.0.1:8000/ws`

### 2) Start the Dashboard (Streamlit)
```bash
streamlit run dashboard/app.py
```
- Opens in browser (real-time visuals). If the DB is empty, ~1K demo events are seeded automatically.

### 3) (Optional) Train the Outbreak Model
```bash
python ai/train_outbreak_model.py
```
- Produces `ai/outbreak_model.joblib` used by the detector (retrain if desired).

---

## Sending Sample HL7 Messages

ADT (Patient admit):
```bash
curl -X POST -H "Content-Type: text/plain" \
  --data-binary @data/sample_adt.hl7 \
  http://127.0.0.1:8000/api/v1/hl7
```

ORU (Lab result - positive):
```bash
curl -X POST -H "Content-Type: text/plain" \
  --data-binary @data/sample_oru.hl7 \
  http://127.0.0.1:8000/api/v1/hl7
```

Send multiple ORUs to simulate outbreak clustering in last 24h.

---

## Dashboard Features

- KPIs: Active outbreaks, care gaps, cases in range, last 7 days
- Hotspots: Color-coded facility prioritization by risk (cases, gaps)
- Trends: Daily infections with 7-day moving average
- Breakdown: Infection treemap + top facilities bar
- Geography: USA scatter-geo for city hotspots; cases-by-state bar
- Triage: Care gap queue table (gaps + recommendations)
- Realtime: Toast notifications on new alerts; WebSocket push
- Filters: Date range, infection types, states

Styling: Custom CSS (glassmorphism, gradients, badges, risk utilities) in `dashboard/style.css`.

---

## AI Components

### Outbreak Detection (ML)
- Model: `IsolationForest` (scikit-learn)
- Feature: rolling case count in last 24h per infection per facility
- Trigger: prediction == -1 (anomaly) → broadcasts `outbreak_alert`

Train & Save:
```bash
python ai/train_outbreak_model.py
```

Runtime: `ai/outbreak_detector.py` loads model, queries SQLite, predicts anomaly, and broadcasts structured payloads.

### Care Gap Analysis (LLM)
- Lightweight OpenAI SDK (no heavy LangChain dependency)
- Prompted clinical audit for Influenza (demo) with JSON-only output
- On outbreak, `find_care_gaps(patient_id, diagnosis)` runs and pushes care-gap alerts

Environment:
```bash
export OPENAI_API_KEY="sk-..."
```

---

## API Reference (Minimal)

### POST `/api/v1/hl7`
- Body: raw HL7 v2 message (`text/plain`)
- Returns: `{ status, message, fhir_resource_type }`

Supported (scope):
- `ADT^A01` → constructs `Patient` (identifier, name)
- `ORU^R01` → constructs `Observation` (status, code, valueString, subject)

Errors:
- `415` if `Content-Type` is not `text/plain`
- `400` for unsupported/invalid HL7

---

## Configuration

`core/config.py`
- `DATABASE_URL`: default `sqlite:///infection_analytics.db`
- `FHIR_SERVER_URL`: optional; if set, `fhir_sender` will call it
- `FACILITY_ID`: logical default facility for ingestion writes
- `OPENAI_API_KEY`: required for LLM care-gap analysis

---

## Troubleshooting

- Pydantic / FHIR resources
  - We use `fhir.resources==7.1.0` (Pydantic v2); ensure compatible `pydantic` not pinned elsewhere.
- orjson / plotly
  - `orjson==3.9.10` is pinned to avoid ABI/name drifts; if you see `OPT_NON_STR_KEYS` errors, ensure old `langsmith/langchain` are uninstalled.
- OpenAI quota (429)
  - Ensure billing/quota is set on your OpenAI account.
- WebSocket issues
  - Check `ws://127.0.0.1:8000/ws` is reachable; dashboard runs a background listener thread.
- Streamlit theme
  - If visuals look off, clear cache: `streamlit cache clear` and refresh.

---

## Security & PHI

This repository is configured for synthetic/demo data. For production:
- De-identify or encrypt PHI at rest and in transit.
- Restrict network access to HL7 and FHIR endpoints.
- Audit logs for AI decisions and notifications.
- Map facility/location using FHIR `Organization`/`Encounter`/`Location` consistently.

---

## Roadmap
- Proper FHIR `Encounter` modeling and references in analytics
- Configurable outbreak thresholds + seasonality-aware models
- EHR-inbox integration + role-based acknowledgment workflows
- CMS/NHSN reporting payloads (ORU/REST) with secure transport
- Calendar heatmap, per-facility profile pages, exportable PDFs

---

## License

Add your license of choice here (e.g., MIT, Apache-2.0).

---

## Acknowledgements

- HL7 v2 and FHIR standards communities
- scikit-learn, FastAPI, Streamlit, Plotly contributors
- OpenAI for LLM API 