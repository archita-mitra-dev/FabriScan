# Maruti FabriScan — Backend Subsystem

> **Production Edge Automated Optical Inspection (AOI) Backend Subsystem**  
> **Maruti Suzuki India Limited (MSIL) — Press Shop Quality Assurance**  
> **Specification Compliance:** `MSIL-FS-SRS-2026-V1.0` | **Architecture:** Python 3.11 / FastAPI / SQLAlchemy 2.x / TimescaleDB / Uvicorn

---

## 1. Subsystem Overview & Responsibilities

The `Backend/` subsystem operates as the core industrial transaction, quality assurance calculation, telemetry persistence, hardware actuator coordination, and audit logging engine for the **Maruti FabriScan** automated sheet-metal inspection system.

### Core Boundaries & Ownership:
- **Backend Owns:**
  - REST API (`/api/v1/*`) and WebSocket pneumatic rejection relay (`/ws/rejection-relay`).
  - Time-series inspection logs partitioned via TimescaleDB hypertables.
  - Sub-20ms pneumatic rejection control with hardware state machines and command idempotency deduplication.
  - Real-time First Time Right (FTR %) and Parts Per Million (PPM) metrics calculation.
  - Automated Vendor Non-Conformance Report (NCR) and Vendor Debit Note generation upon defect rate > 50 PPM.
  - Cryptographic audit trail with RFC 8785 canonical JSON serialization and SHA-256 hash chaining (IATF 16949 Section 8.5.2 compliance).
  - Role-Based Access Control (RBAC) with Argon2id password hashing and JWT authentication.
  - Automated PDF report generation (ReportLab) formatted for Maruti Suzuki Press Shop standards.
  - Multi-station plant line topology, batch lifecycle state machine, and camera calibration persistence.
- **Backend Does NOT Own:**
  - YOLOv8/ONNX model inference, image preprocessing, and segmentation (owned by Archita's `AI/` subsystem).
  - Browser UI rendering and client visualizations (owned by Souvik's `Frontend` subsystem).

---

## 2. Target Directory Structure

```text
Backend/
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI application factory, middleware, exception handlers
│   │
│   ├── core/
│   │   ├── config.py               # Pydantic Settings v2 configuration
│   │   ├── constants.py            # Defect classes, severities, roles, system limits
│   │   ├── exceptions.py           # Structured domain exceptions
│   │   ├── lifecycle.py            # Startup/shutdown lifecycle, DB init, actuator bootstrap
│   │   ├── logging.py              # Structured JSON logging with X-Request-ID correlation
│   │   └── security.py             # Argon2id password hashing, JWT encoding/decoding, RBAC dependencies
│   │
│   ├── api/
│   │   ├── router.py               # Central versioned router (/api/v1/)
│   │   └── v1/
│   │       ├── auth.py             # Authentication & user profile endpoints
│   │       ├── batches.py          # Batch lifecycle, metrics & closure endpoints
│   │       ├── calibration.py      # Camera pixel/mm calibration endpoints
│   │       ├── health.py           # Liveness & readiness probes
│   │       ├── inspections.py      # High-speed inspection ingestion & query endpoints
│   │       ├── lines.py            # Press shop production line topology
│   │       ├── reports.py          # PDF NCR report downloads & debit notes
│   │       ├── suppliers.py        # Vendor directory endpoints
│   │       ├── system.py           # Hardware status, E-STOP, and line state controls
│   │       └── users.py            # User management (Administrator only)
│   │
│   ├── schemas/
│   │   ├── auth.py                 # Login, tokens, user representations
│   │   ├── batch.py                # Batch creation, status, metrics
│   │   ├── calibration.py          # Camera calibration payloads
│   │   ├── common.py               # Standardized success/error envelopes
│   │   ├── defect.py               # Defect bounding box & polygon schemas
│   │   ├── inspection.py           # SRS-compliant inspection record request/response
│   │   ├── line.py                 # Plant line schemas
│   │   ├── report.py               # Non-conformance & debit note schemas
│   └── supplier.py             # Vendor schemas
│   │
│   ├── models/
│   │   ├── audit.py                # Append-only SHA-256 hash-chained audit events
│   │   ├── base.py                 # SQLAlchemy declarative base with naming conventions
│   │   ├── batch.py                # Batch records with atomic defect counters
│   │   ├── calibration.py          # Versioned camera optical calibration configs
│   │   ├── defect.py               # Normalized inspection defect entries
│   │   ├── inspection.py           # TimescaleDB hypertable inspection logs
│   │   ├── model_registry.py       # AI model deployment metadata
│   │   ├── plant_line.py           # Press shop production lines
│   │   ├── rejection.py            # Actuator rejection events & Vendor debit notes
│   │   ├── supplier.py             # Certified raw material vendors
│   │   └── user.py                 # System users & hashed credentials
│   │
│   ├── repositories/               # Async database access abstractions
│   ├── services/                   # Business logic, FTR/PPM calculation, report generator
│   ├── actuator/                   # Pneumatic actuator abstraction, PLC & mock gateways
│   ├── websocket/                  # WebSocket connection manager & rejection relay
│   ├── database/                   # Async engine, connection pooling, TimescaleDB init
│   └── utils/                      # RFC 8785 canonical hashing, UTC timestamps, pagination
│
├── migrations/                     # Alembic migration scripts
├── tests/                          # 40-test comprehensive test suite
│   ├── api/                        # REST endpoint integration tests
│   ├── integration/                # End-to-end inspection pipeline tests
│   ├── security/                   # RBAC, expired token, and injection tests
│   ├── unit/                       # FTR/PPM, SHA-256 canonical hashing, actuator state tests
│   └── websocket/                  # WebSocket actuator relay & ACK tests
│
├── Dockerfile                      # Production container definition (Python 3.11-slim)
├── docker-compose.yml              # Local production-mirror (Backend + TimescaleDB)
├── requirements.txt                # Pinned production dependencies
├── alembic.ini                     # Migration configuration
└── README.md                       # This document
```

---

## 3. Technology Stack

- **Language:** Python 3.10+ (Tested on Python 3.11)
- **Web Framework:** FastAPI 0.115+
- **ASGI Server:** Uvicorn with `uvloop` (Linux) / asyncio event loop
- **Database:** PostgreSQL 15+ with TimescaleDB extension
- **Database Driver:** `asyncpg` (Production) / `aiosqlite` (Testing & Isolated Mock Dev)
- **ORM:** SQLAlchemy 2.0+ (Declarative Async Engine)
- **Data Validation & Settings:** Pydantic v2 & Pydantic-Settings v2
- **Database Migrations:** Alembic 1.14+
- **Authentication & Cryptography:** PyJWT, `argon2-cffi` (Argon2id password hashing)
- **PDF Generation:** ReportLab 4.2+ (Maruti Suzuki Standard Non-Conformance Report)
- **HTTP Client:** HTTPX (async client for tests and integrations)
- **Testing:** pytest, pytest-asyncio

---

## 4. Local Development Setup

### 4.1 Prerequisites
- Python 3.10 or higher installed.
- PowerShell (Windows) or Bash (Linux/macOS).
- PostgreSQL 15 with TimescaleDB (optional for local SQLite mock mode, required for full time-series deployment).

### 4.2 Setup Virtual Environment

**Windows (PowerShell):**
```powershell
cd Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

**Linux / macOS (Bash):**
```bash
cd Backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4.3 Environment Configuration
Copy the sample environment file:
```bash
cp .env.example .env
```

Key environment configuration variables:
```ini
APP_NAME=Maruti FabriScan Backend
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000
DEBUG=True

# Database Configuration
# Local SQLite for testing/standalone dev:
DATABASE_URL=sqlite+aiosqlite:///./fabriscan_dev.db
# TimescaleDB / PostgreSQL 15 production:
# DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/fabriscan

# Security & Authentication
JWT_SECRET=maruti-fabriscan-super-secure-production-key-change-me
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=480

# Actuator Gateway Mode (mock | websocket | plc)
ACTUATOR_MODE=mock
ACTUATOR_PULSE_DURATION_MS=250

# Storage Paths
REPORT_STORAGE_PATH=./reports
EVIDENCE_STORAGE_PATH=./evidence
```

### 4.4 Run Database Migrations
To apply database schema changes using Alembic:
```bash
alembic upgrade head
```

For an existing development database that was initially created by `create_all` and has
no Alembic revision recorded, first stamp the revision matching its schema, then upgrade:
```bash
alembic stamp 002_inspection_evidence
alembic upgrade head
```
Use this baseline stamp only when the database already contains the schema and evidence
table from revision `002`; it does not apply schema changes itself.

To generate an offline SQL migration script:
```bash
alembic upgrade head --sql
```

### 4.5 Start Development Server

For standalone local development or demos, start the API against the repository's
SQLite development database from PowerShell:

```powershell
.\start-local.ps1
```

This explicitly selects `Backend/fabriscan_dev.db` and the development environment,
so values in `.env` cannot leave model metadata and camera-calibration requests
waiting on an unavailable remote database. The AI model registry and ONNX artifact
are still loaded from `AI/models/`; the frontend verifies the model checksum and
requires a valid calibration before enabling inference.

For a TimescaleDB-backed local environment, start the local TimescaleDB service first,
then run the backend from `Backend/`:

```powershell
docker compose up -d timescaledb
```

Wait for the `timescaledb` container health check to pass before starting the backend. The
compose service uses `restart: unless-stopped`, so Docker Desktop must be running for the
database to be available after a machine restart. The credentials in `Backend/.env` must
match the local TimescaleDB settings in `docker-compose.yml`.

Then start the API:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive API documentation will be available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

---

## 5. Seed Users & Personas

During application startup (`lifespan`), the system automatically ensures default industrial role personas are initialized if not present:

| Username | Role | Default Password | Permissions & Scope |
| :--- | :--- | :--- | :--- |
| `admin` | `SYSTEM_ADMINISTRATOR` | `Admin@1234` | Full system access, user administration, configuration |
| `supervisor` | `PLANT_QA_SUPERVISOR` | `Super@1234` | Threshold overrides, calibration modification, batch closure |
| `inspector` | `LINE_QC_INSPECTOR` | `Inspect@1234` | Inspection submission, live monitoring, panel acknowledgement |
| `tata_qa` | `SUPPLIER_QA` | `Supplier@1234` | Supplier-specific NCR reports and debit note reviews |

In `APP_ENV=development`, startup also creates the inspection demo references when absent: `LINE_04`, `TATA_STEEL_BOKARO`, active batch `BATCH-2026-10-A`, and a baseline `CAM-01` calibration. The baseline is for development demonstration only and must be replaced by a measured calibration before production use. These records are never seeded in other environments.

---

## 6. Testing

The backend includes a comprehensive 40-test automated test suite covering unit calculations, API endpoints, WebSocket actuators, RBAC security, and end-to-end pipelines.

Run the test suite:
```bash
pytest -v
```

Run test suite with coverage report:
```bash
pytest -v --cov=app --cov-report=term-missing
```

Test breakdown:
- `tests/unit/test_quality_metrics.py`: FTR %, PPM, division-by-zero protection, 50 PPM NCR trigger rule.
- `tests/unit/test_hashing.py`: RFC 8785 canonical JSON sorting and SHA-256 hash chaining.
- `tests/unit/test_security.py`: Argon2id password verification, JWT expiration, and claims.
- `tests/unit/test_actuator.py`: Actuator state machine transitions, timeout handling, duration safety clamp.
- `tests/api/test_inspections_api.py`: Inspection payload validation, defect normalization, HTTP 201 responses.
- `tests/api/test_batches_api.py`: Batch creation, metric queries, atomic counters.
- `tests/api/test_reports_api.py`: ReportLab PDF generation, streaming response, path traversal protection.
- `tests/security/test_security_rbac.py`: Role enforcement, unauthorized role rejections (HTTP 403), token expiry (HTTP 401).
- `tests/websocket/test_websocket_rejection.py`: Microcontroller rejection relay WebSocket, heartbeat, ACK parsing.
- `tests/integration/test_end_to_end_pipeline.py`: Complete inspection -> decision -> actuator trigger -> NCR trigger -> audit hash chain test.

---

## 7. AI ↔ Backend Contract Specification

The interface between Archita's AI inference pipeline and the Backend is strictly governed by the following contract. The Backend expects structured inspection outputs sent to:

```http
POST /api/v1/inspections/record
Content-Type: application/json
Authorization: Bearer <jwt-token>
```

### Request Payload Schema:
```json
{
  "station_id": "STATION-MANESAR-PS04",
  "batch_id": "BATCH-STEEL-TATA-9941A",
  "conveyor_speed_mps": 0.85,
  "defects_detected": [
    {
      "defect_class": "scratches",
      "confidence": 0.9412,
      "surface_area_mm2": 14.82,
      "severity": "CRITICAL",
      "bbox_normalized": [0.32, 0.45, 0.12, 0.08],
      "polygon_contour": [[120, 300], [135, 310], [140, 330]]
    }
  ],
  "rejection_actuated": true,
  "frame_timestamp": "2026-09-27T22:15:30.124Z",
  "model_version": "yolov8x-fabric-v1.4",
  "calibration_version": "CALIB-STATION-MANESAR-PS04-20261001",
  "image_blob_uri": "evidence/2026-09-27/frame_9941_defect.jpg",
  "idempotency_key": "EVT-20260927-221530-124-PS04"
}
```

### Response Schema (`HTTP 201 Created`):
```json
{
  "status": "LOGGED",
  "audit_uuid": "e7b1c4a0-5cb2-4f8e-9d21-43210abced4f",
  "batch_current_ftr": 99.71,
  "line_action": "HOLD_REVERT_READY"
}
```

### Defect Classes Recognized:
1. `crazing`
2. `inclusion`
3. `patches`
4. `pitted_surface`
5. `rolled_in_scale`
6. `scratches`

### Severity Mapping:
- `MINOR`: Micro-abrasions (< 5.0 mm²), non-structural cosmetic anomalies.
- `MAJOR`: Surface flaws (5.0 - 25.0 mm²), potential stamping fracture precursors.
- `CRITICAL`: Through-tears, severe scale inclusions (> 25.0 mm²). Automatically trips the pneumatic rejection actuator.

---

## 8. Frontend ↔ Backend Contract Specification

For Souvik's Frontend subsystem, the Backend exposes dedicated, strongly-typed endpoints for live monitoring and operator actions:

| Method | Endpoint | Description | Role Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/login` | Authenticate with username/password, obtain JWT | Public |
| `GET` | `/api/v1/auth/me` | Fetch active user identity and role claims | Any authenticated |
| `GET` | `/api/v1/batches` | List batches with pagination and status filters | Any authenticated |
| `POST` | `/api/v1/batches` | Create a new production batch | Supervisor, Admin |
| `GET` | `/api/v1/batches/{id}/metrics` | Real-time batch metrics (Total, Defective, FTR %, PPM) | Any authenticated |
| `POST` | `/api/v1/batches/{id}/close` | Complete/close an active production batch | Supervisor, Admin |
| `GET` | `/api/v1/inspections` | Paginated inspection history with multi-field filtering | Any authenticated |
| `GET` | `/api/v1/inspections/{id}` | Detailed inspection record with normalized defects | Any authenticated |
| `POST` | `/api/v1/inspections/{id}/override`| Operator manual override of an inspection decision | Supervisor, Admin |
| `GET` | `/api/v1/reports/non-conformance/{batch_id}` | Download official MSIL Non-Conformance PDF report | Any authenticated |
| `GET` | `/api/v1/reports/debit-notes` | List generated Vendor Debit Notes | Any authenticated |
| `GET` | `/api/v1/system/status` | Line operational state, actuator status, E-STOP flag | Any authenticated |
| `POST` | `/api/v1/system/emergency-stop` | Industrial emergency stop trigger | Any authenticated |
| `POST` | `/api/v1/system/reset-emergency-stop` | Reset industrial emergency stop interlock | Supervisor, Admin |
| `GET` | `/api/v1/calibration/{camera_id}` | Retrieve active optical calibration (`pixels_per_mm`) | Any authenticated |
| `PUT` | `/api/v1/calibration/{camera_id}` | Update optical calibration configuration | Supervisor, Admin |

---

## 9. Industrial Control & Actuator Subsystem

### 9.1 High-Speed Critical Path vs. Asynchronous Path
Inspection processing explicitly separates the sub-20ms physical rejection command path from asynchronous database persistence and PDF generation:

```text
[Camera Frame / AI Output]
            │
            ▼
[Inspection Ingestion]
            │
     ┌──────┴─────────────────────────────────┐
     │                                        │
     ▼ (Critical Path < 20ms)                 ▼ (Async Background Path)
[Defect Severity Evaluation]         [Database Persistence (TimescaleDB)]
     │                                        │
     ▼                                        ▼
[Actuator Gateway Trip Command]      [Atomic Batch Counter Increment]
     │                                        │
     ▼                                        ▼
[Pneumatic Ejector Pulse (250ms)]    [PPM > 50 Evaluation -> Debit Note]
                                              │
                                              ▼
                                     [RFC 8785 Canonical SHA-256 Audit Chain]
```

### 9.2 WebSocket Rejection Relay (`/ws/rejection-relay`)
Hardware microcontrollers (e.g., ESP32 / Industrial Gateway) connect to:
```text
ws://localhost:8000/ws/rejection-relay?client_id=ACTUATOR_LINE_04
```

Outgoing Trip Command Payload:
```json
{
  "command": "TRIGGER_PNEUMATIC_EJECTOR",
  "line_id": "LINE_04",
  "duration_ms": 250,
  "timestamp_us": 1727475330124000,
  "command_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

Microcontroller Ingoing ACK Payload:
```json
{
  "command_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "ACK",
  "timestamp_us": 1727475330128000
}
```

### 9.3 Safety Interlocks
Commands are strictly blocked by the actuator state machine if:
1. Production line state is not `RUNNING`.
2. Actuator enabled flag is `False`.
3. System `emergency_stop_tripped` is `True`.
4. Actuator state machine is currently in `ACTUATOR_FAULT`.

---

## 10. Quality Metrics & Automated Non-Conformance Reporting

### 10.1 Mathematical Formulas
- **First Time Right (FTR %):**
  $$\text{FTR} = \frac{N_{\text{total}} - N_{\text{rejected}}}{N_{\text{total}}} \times 100$$
  *(Guarded against division-by-zero: Returns `100.0%` if $N_{\text{total}} = 0$)*

- **Parts Per Million (PPM):**
  $$\text{PPM} = \frac{N_{\text{rejected}}}{N_{\text{total}}} \times 1,000,000$$
  *(Guarded against division-by-zero: Returns `0.0` if $N_{\text{total}} = 0$)*

### 10.2 Automated NCR & Debit Note Trigger
Per `MSIL-FS-SRS-2026-V1.0`:
When the cumulative defect rate for an active batch exceeds **50.0 PPM**, the backend autonomously:
1. Instantiates a `VendorDebitNote` record in the database.
2. Calculates the penalty amount: `Base Fee INR 5,000 + (Defect Count × INR 750)`.
3. Compiles an official Non-Conformance PDF report via ReportLab formatted with MSIL letterhead, batch telemetry, defect breakdown, and cryptographic audit hash.
4. Stores the generated report at `reports/MSIL_NCR_{batch_id}.pdf` with path-traversal sanitization.

---

## 11. Containerized Deployment (Docker & Compose)

### 11.1 Build and Run via Docker Compose
To run the complete production-grade stack (TimescaleDB + FastAPI Backend) in an isolated network:

```bash
docker compose up --build -d
```

Check status and logs:
```bash
docker compose ps
docker compose logs -f backend
```

Stop stack:
```bash
docker compose down
```

### 11.2 Standalone Docker Container
```bash
docker build -t maruti-fabriscan-backend:latest .
docker run -d -p 8000:8000 --env-file .env maruti-fabriscan-backend:latest
```

---

## 12. Security & Compliance Summary

- **Authentication:** JWT HS256 with Argon2id password hashing (Parameters: $m=65536, t=3, p=4$).
- **Audit Logging:** Append-only cryptographic hash chain complying with IATF 16949 Section 8.5.2.
- **Air-Gapped Operation:** All dependencies, databases, font files, and PDF generation tools run completely offline with zero external cloud dependencies.
