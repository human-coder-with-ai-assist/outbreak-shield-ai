# Outbreak Shield AI: Protecting seniors against infections outbreak

## Executive Summary
Outbreak Shield AI is a real-time surveillance platform for nursing homes that transforms HL7 v2 clinical data into FHIR‑aligned resources, detects infection outbreaks within hours, identifies actionable care gaps, and delivers instant, prioritized insights through a live, enterprise-grade dashboard.

Why we built it: Outbreaks in long‑term care facilities are devastating and too often detected late. Frontline staff juggle multiple systems and manual reporting while infections accelerate among the most vulnerable residents. We designed Outbreak Shield AI to turn routine HL7 data into early, actionable intelligence that saves lives and reduces avoidable hospital transfers.

Key facts underscoring the need:
- COVID‑19 in aged-care facilities: ~45% resident attack rate; ~23% case fatality in outbreaks (systematic review) [PMC].
- Norovirus in U.S. LTCFs (2009–2018): 13,092 outbreaks; 416,284 cases; ~21.6 hospitalizations and ~2.3 deaths per 1,000 cases among residents [PubMed, PMC].
- Mortality increases during norovirus outbreaks: deaths rose ~11% (41.9 → 53.7 per home‑year) across 308 nursing homes [PubMed, JAMA Network].
- Respiratory infections (Ontario, pre‑COVID): 64,829 cases and 1,969 deaths (2014–2019); single‑room designs could halve outbreak‑related deaths [NCBI].
- COVID‑19 fatalities in U.S. nursing homes: early reports estimated >40% of U.S. COVID deaths, totaling >50,000 [Axios].
- C. difficile mortality: gastroenteritis‑related deaths more than doubled (1999–2007), largely driven by C. diff; ≥65 accounted for 83% of deaths [PubMed].

Context & relevance (illustrative):

| Infection Type | Impact on Seniors in LTCFs |
|---|---|
| COVID‑19 | Attack rate ~45%; case fatality ~23% |
| Norovirus | Hundreds of hospitalizations and multiple deaths annually |
| Respiratory infections | Tens of thousands of cases; significant mortality; >50% potentially reducible by design changes |
| Gastrointestinal pathogens (e.g., C. diff.) | Elderly bear the majority of mortality burden |

Implication: Rapid detection and targeted interventions matter. Early isolation and appropriate therapy (e.g., timely antivirals/antibiotics) can reduce transmission, complications, and deaths. Outbreak Shield AI provides the continuous surveillance and AI‑assisted guidance facilities need to act within hours—not days.

- Ingests ADT/ORU HL7 v2, normalizes to FHIR concepts (Patient, Observation)
- Stores signals in a lightweight analytics store for fast aggregation
- ML anomaly detection flags outbreaks early; LLM identifies care gaps
- Real-time WebSocket alerts update the dashboard without refresh
- Prioritization view ranks facilities by risk for rapid physician action

---

## System Architecture

![Component Architecture](diagrams/component.png)

Key flows:
- ADT/ORU messages arrive at `/api/v1/hl7`
- Positive infection events are persisted and analyzed
- Outbreak and care-gap alerts broadcast instantly to the dashboard

---

## Data Flow (Sequence)

![Sequence](diagrams/sequence.png)

1. HL7 v2 message (ADT/ORU) is posted to the API
2. Parsed to FHIR-aligned Patient/Observation
3. Positive events logged to SQLite
4. Outbreak detector runs anomaly detection
5. Alerts broadcast via WebSocket and dashboard updates instantly
6. Care gap analyzer (LLM) returns gaps and recommendations

---

## HL7 → FHIR Mapping (Essentials)
- ADT^A01
  - PID‑3 → Patient.identifier
  - PID‑5 → Patient.name (family, given)
- ORU^R01
  - OBX‑11 → Observation.status (F→final, P→preliminary, C→corrected)
  - OBX‑3 → Observation.code (LOINC)
  - OBX‑5 → Observation.valueString (simplified)
  - PID‑3 → Observation.subject (Patient reference)

Facility context (recommended canonical modeling):
- `facility_id` → `Organization.identifier`
- `Encounter.serviceProvider` → Reference(Organization)
- `Observation.encounter` → Reference(Encounter)
- `Location` for unit/room; `Location.managingOrganization` → Organization

---

## Analytics Data Model

Table: `infection_events`
- id (PK)
- facility_id (TEXT)
- patient_id (TEXT)
- infection_code (TEXT)
- infection_name (TEXT)
- event_timestamp (DATETIME)

Rationale: Flat schema enables fast aggregation and anomaly detection.

---

## AI: Outbreak Detection (ML)
- Model: IsolationForest (scikit‑learn)
- Feature: Rolling per‑facility, per‑infection case count (e.g., last 24h)
- Inference: `predict([[count]])` → `-1` marks anomaly (outbreak)

Benefits:
- Learns baseline behavior (facility size, seasonality patterns)
- Detects sudden changes without hand-tuned thresholds

---

## AI: Care Gap Analysis (LLM)
- Purpose: flag missing/late actions (antivirals, isolation orders, follow‑ups)
- Implementation: OpenAI SDK; strict JSON-only prompt → structured gaps & recommendations
- Triggered when an outbreak is confirmed or on-demand

Clinical value:
- Converts unstructured clinical notes/orders into an audit of protocol adherence
- Presents actionable recommendations for rapid physician intervention

---

## Dashboard & Prioritization
- Live KPIs: Active Outbreaks, Care Gaps, Cases in Range, Last 7 Days
- Hotspots with color-coded risk: Risk = 2×cases + 3×care_gaps
- Visuals: trend w/ 7‑day MA, treemap, top facilities, geographic spread
- Filters: date range, infection types, states
- Toast notifications on new alerts

---

## Technology Stack
- Backend: FastAPI, WebSockets
- HL7: python‑hl7; FHIR: fhir.resources + optional FHIR server
- Database: SQLite (portable, file-based)
- ML: scikit‑learn IsolationForest (joblib persistence)
- LLM: OpenAI SDK
- Frontend: Streamlit, Plotly, custom CSS

---

## Security & Operations
- Encryption in transit and at rest (production)
- Access controls for API and dashboard
- Deterministic JSON payloads for audit/reporting
- Standardized FHIR modeling for facility/encounter/location

---

## Impact for Senior Community
- Faster detection of clusters → earlier isolation and treatment
- Fewer missed steps in care protocols
- Prioritized attention to highest‑risk facilities
- Potential reduction in hospital transfers and complications

---

## Appendix: Interfaces
- API: `POST /api/v1/hl7` (text/plain)
- WebSocket: `/ws` (JSON outbreak_alert, care_gap_alert)
- SQLite: `infection_events` table for analytics 