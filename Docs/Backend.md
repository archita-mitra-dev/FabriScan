# MARUTI FABRISCAN
## BACKEND ENGINEERING, DATA PLATFORM & INDUSTRIAL INTEGRATION SPECIFICATION

**Project:** Maruti FabriScan — Edge Automated Optical Inspection  
**Reference SRS:** MSIL-FS-SRS-2026-V1.0  
**Subsystem:** Backend / Data / API / Industrial Integration  
**Status:** Proposed Engineering Baseline  
**Primary Runtime:** Python 3.10+ / FastAPI / Uvicorn  
**Database:** PostgreSQL 15 + TimescaleDB  
**Deployment:** Docker Engine 24+ / Ubuntu 22.04 LTS  
**Communication:** REST + WebSocket  
**Authentication:** JWT  
**Audit Integrity:** SHA-256  
**Operating Model:** Air-gapped factory LAN  
**Availability Target:** 99.95% during active shift hours  
**Primary Responsibility:** Persist, coordinate, secure, aggregate and expose FabriScan inspection data while providing the low-latency interface to the industrial actuation layer.

---

# 1. PURPOSE

The FabriScan backend is the **central coordination and persistence layer** connecting the edge AI client, operators, production data, quality systems and industrial actuation infrastructure.

The backend is responsible for:

1. API communication
2. inspection-event ingestion
3. production-line management
4. batch management
5. supplier management
6. inspection history
7. FTR/PPM aggregation
8. audit trails
9. authentication
10. role-based authorization
11. calibration configuration
12. model/configuration metadata
13. WebSocket actuator communication
14. rejection-event coordination
15. report generation
16. NCR/debit-note generation
17. image/evidence references
18. system health
19. configuration management
20. industrial gateway integration

The backend is **not** responsible for neural-network inference itself.

The intended separation is:

```text
AI/CV Engine
     ↓
Inspection Result
     ↓
Backend API
     ↓
Persistence + Business Rules
     ↓
Reports / Analytics / Audit
     ↓
Industrial Gateway
```

---

# 2. BACKEND'S PLACE IN THE FABRISCAN ARCHITECTURE

```text
                    ┌─────────────────────┐
                    │     FRONTEND        │
                    │ React / Browser     │
                    └──────────┬──────────┘
                               │
                         REST / WS
                               │
                               ▼
                    ┌─────────────────────┐
                    │      BACKEND        │
                    │ FastAPI / Uvicorn   │
                    └──────────┬──────────┘
                               │
             ┌─────────────────┼─────────────────┐
             │                 │                 │
             ▼                 ▼                 ▼
      PostgreSQL/          Reporting          Industrial
       TimescaleDB          Engine             Gateway
             │                 │                 │
             ▼                 ▼                 ▼
       Inspection          NCR/PDF            PLC/Relay
       History             Reports             Ejector
```

The SRS explicitly defines FastAPI/Uvicorn, PostgreSQL/TimescaleDB and REST/WebSocket interfaces as part of the server environment.

---

# 3. REQUIREMENT CLASSIFICATION

This document distinguishes implementation status.

### `[SRS-MUST]`

Explicitly required by the existing SRS.

### `[SRS-SHOULD]`

Explicitly recommended by the existing SRS.

### `[PROPOSED]`

Recommended engineering implementation detail not explicitly mandated by the SRS.

### `[FUTURE]`

Useful extension that should not be treated as part of the current MVP unless separately approved.

---

# 4. BACKEND TECHNOLOGY STACK

## 4.1 Programming Language

### Python 3.10+

The SRS specifies Python 3.10+.

Recommended use:

- API development
- business logic
- database integration
- report generation
- industrial communication
- authentication
- background processing
- validation

---

# 5. API FRAMEWORK

## FastAPI

FastAPI is the primary HTTP API framework.

Responsibilities:

- REST API
- request validation
- response serialization
- dependency injection
- authentication dependencies
- OpenAPI generation
- WebSocket endpoints

Example:

```python
from fastapi import FastAPI

app = FastAPI(
    title="FabriScan API",
    version="1.0.0"
)
```

---

# 6. ASGI SERVER

## Uvicorn

Run FastAPI using Uvicorn.

Example:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Production deployment should use a process strategy appropriate to the target machine.

---

# 7. Database

## PostgreSQL 15

PostgreSQL is the relational database foundation.

Use it for:

- plant configuration
- users
- roles
- suppliers
- batches
- calibration
- model metadata
- inspection records
- audit records
- report metadata

The SRS specifies PostgreSQL 15 with TimescaleDB.

---

# 8. TimescaleDB

TimescaleDB should be used for high-volume inspection event data.

The primary candidate is:

```text
inspection_logs
```

because inspections are inherently time-series data.

The SRS explicitly converts `inspection_logs` into a TimescaleDB hypertable.

---

# 9. ORM / DATABASE ACCESS

### Proposed: SQLAlchemy 2.x

Use SQLAlchemy for:

- database models
- queries
- transactions
- relationships
- migrations integration

Avoid putting raw SQL throughout the application.

Raw SQL remains appropriate for:

- specialized TimescaleDB queries
- performance-critical aggregations
- migrations
- database-specific operations

---

# 10. DATABASE MIGRATIONS

### Proposed: Alembic

Use Alembic for schema migrations.

Example:

```bash
alembic revision --autogenerate -m "create inspection logs"
```

Then:

```bash
alembic upgrade head
```

Production databases must never be modified manually as the normal deployment procedure.

---

# 11. VALIDATION

### Pydantic

Use Pydantic models for:

- API request validation
- API response schemas
- configuration validation
- WebSocket message validation
- internal DTOs

Example:

```python
class DefectDetection(BaseModel):
    defect_class: str
    confidence: float
    surface_area_mm2: float
    severity: str
```

---

# 12. API VERSIONING

All production API routes should live under:

```text
/api/v1/
```

The SRS already defines:

```text
/api/v1/inspections/record
```

as the inspection ingestion endpoint.

Recommended structure:

```text
/api/v1/
    auth/
    inspections/
    batches/
    lines/
    suppliers/
    reports/
    calibration/
    models/
    system/
    users/
```

---

# 13. PROJECT STRUCTURE

Recommended backend structure:

```text
backend/
│
├── app/
│   ├── main.py
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── auth.py
│   │       ├── inspections.py
│   │       ├── batches.py
│   │       ├── lines.py
│   │       ├── suppliers.py
│   │       ├── reports.py
│   │       ├── calibration.py
│   │       ├── models.py
│   │       └── system.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   ├── logging.py
│   │   └── exceptions.py
│   │
│   ├── db/
│   │   ├── session.py
│   │   ├── base.py
│   │   └── models/
│   │
│   ├── schemas/
│   │
│   ├── services/
│   │   ├── inspection_service.py
│   │   ├── batch_service.py
│   │   ├── report_service.py
│   │   ├── audit_service.py
│   │   └── supplier_service.py
│   │
│   ├── industrial/
│   │   ├── websocket.py
│   │   ├── plc.py
│   │   └── relay.py
│   │
│   ├── reports/
│   │
│   └── workers/
│
├── migrations/
├── tests/
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
└── requirements.txt
```

---

# 14. APPLICATION LAYERS

Use a layered architecture.

```text
HTTP / WebSocket
       ↓
API Router
       ↓
Schema Validation
       ↓
Service Layer
       ↓
Repository / Database
       ↓
PostgreSQL
```

Industrial communication should remain separately abstracted:

```text
Service Layer
       ↓
Actuator Gateway
       ↓
WebSocket / TCP
       ↓
PLC / Relay
```

---

# 15. MAIN BACKEND MODULES

The backend can be divided into:

1. API Gateway
2. Inspection Service
3. Production Service
4. Batch Service
5. Quality Analytics Service
6. Audit Service
7. Authentication Service
8. Authorization Service
9. Supplier Service
10. Reporting Service
11. Industrial Actuation Service
12. Configuration Service
13. System Health Service
14. Evidence/Image Service

---

# 16. API GATEWAY

The FastAPI application acts as the API gateway for the FabriScan application.

Responsibilities:

- routing
- authentication
- validation
- rate control where applicable
- response formatting
- error handling
- API versioning

---

# 17. INSPECTION SERVICE

The inspection service receives AI results from edge clients.

Input:

```text
station
batch
speed
defects
rejection state
timestamp
```

Output:

```text
audit ID
current FTR
line action
```

The SRS defines exactly this interaction through:

```text
POST /api/v1/inspections/record
```

with a `201 Created` response.

---

# 18. INSPECTION REQUEST

Baseline structure:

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
      "bbox_normalized": [0.32, 0.45, 0.12, 0.08]
    }
  ],
  "rejection_actuated": true,
  "frame_timestamp": "2026-09-27T22:15:30.124Z"
}
```

This structure is explicitly defined by the SRS.

---

# 19. REQUEST VALIDATION

The backend must validate:

### Station

Must correspond to a known station.

### Batch

Must exist and be active.

### Conveyor speed

Must be numeric and within configured operational bounds.

### Defect class

Must belong to the supported class enum.

### Confidence

Must be:

```text
0.0 ≤ confidence ≤ 1.0
```

### Area

Must be:

```text
≥ 0
```

### Severity

Must be:

```text
MINOR
MAJOR
CRITICAL
```

### Bounding box

Must contain normalized coordinates within the expected range.

---

# 20. RESPONSE

Baseline response:

```json
{
  "status": "LOGGED",
  "audit_uuid": "e7b1c4a0-5cb2-4f8e-9d21-43210abced4f",
  "batch_current_ftr": 99.71,
  "line_action": "HOLD_REVERT_READY"
}
```

The response format is specified in the SRS.

---

# 21. IDEMPOTENCY

This is a recommended production enhancement.

Inspection requests can potentially be retransmitted if the network temporarily fails.

Therefore each inspection should have an idempotency identifier.

Example:

```text
inspection_id
```

If the same event is submitted twice:

```text
request 1 → stored
request 2 → recognized as duplicate
```

The system must not double-count:

- defects
- rejected panels
- PPM
- debit amounts

---

# 22. TIMESTAMP HANDLING

The system should store timestamps in UTC internally.

The SRS includes UTC+05:30 in its inspection-record requirement and provides ISO timestamps in its API examples.

Recommended:

```text
database:
UTC

API:
ISO-8601

UI:
plant/local timezone
```

Never store ambiguous local timestamps.

---

# 23. BATCH SERVICE

The batch service manages production lots.

Responsibilities:

- create batch
- start batch
- close batch
- associate supplier
- associate material grade
- count inspections
- count defects
- calculate quality metrics

The SRS defines `batch_records` with:

- batch ID
- line ID
- supplier code
- material grade
- start time
- total inspected
- total defects.

---

# 24. BATCH LIFECYCLE

```text
CREATED
   ↓
ACTIVE
   ↓
PAUSED
   ↓
ACTIVE
   ↓
COMPLETED
```

Optional exceptional state:

```text
ABORTED
```

The exact lifecycle is a proposed extension and should be aligned with plant operations.

---

# 25. PRODUCTION LINE SERVICE

Manage:

```text
line_id
plant_code
station_name
is_active
```

The baseline `plant_lines` table is defined by the SRS.

---

# 26. SUPPLIER SERVICE

Supplier information should be linked to batches.

Example:

```text
Supplier
   ↓
Material Batch
   ↓
Inspection Events
   ↓
Defect Rate
   ↓
NCR
```

The backend should never generate a supplier debit note without traceability to a specific batch.

---

# 27. INSPECTION DATA MODEL

Baseline entity:

```text
InspectionLog
```

Fields:

```text
inspection_id
timestamp
batch_id
defect_class
surface_area_mm2
severity
is_rejected
image_blob_uri
sha256_hash
```

The SRS explicitly defines these fields.

---

# 28. IMPORTANT DATA-MODEL CONSIDERATION

The current SRS's `inspection_logs` schema represents a defect event.

However, one physical panel can potentially have:

```text
multiple defects
```

Therefore a future normalized model could use:

```text
Inspection
   │
   ├── Defect 1
   ├── Defect 2
   └── Defect 3
```

instead of treating each defect as a completely independent inspection.

This should be resolved before implementation because the API already permits:

```text
defects_detected: [...]
```

multiple defects per event.

---

# 29. RECOMMENDED DATA MODEL

A more extensible architecture:

```text
PlantLine
   │
   └── Batch
         │
         └── Inspection
                │
                ├── Defect
                ├── Defect
                └── Defect
```

Additional:

```text
Batch
  │
  └── Supplier
```

and:

```text
Inspection
  │
  └── Evidence
```

---

# 30. DATABASE TABLES

Recommended production schema:

```text
plant_lines
stations
users
roles
user_roles
suppliers
batch_records
inspection_events
inspection_defects
inspection_evidence
calibration_configs
model_versions
rejection_events
audit_logs
vendor_debit_notes
system_events
```

The SRS currently mandates/defines the core tables around lines, batches, inspections and vendor debit notes; the remaining tables are proposed extensions.

---

# 31. DATABASE PRIMARY KEYS

Use:

### Line

```text
VARCHAR
```

### Batch

```text
VARCHAR
```

### Inspection

```text
UUID
```

### Defect

```text
UUID
```

### Audit Event

```text
UUID
```

UUIDs reduce collision risk for distributed edge clients.

---

# 32. FOREIGN KEYS

Examples:

```text
batch_records.line_id
    → plant_lines.line_id
```

```text
inspection_events.batch_id
    → batch_records.batch_id
```

```text
vendor_debit_notes.batch_id
    → batch_records.batch_id
```

Referential integrity must be enforced by PostgreSQL rather than only by application code.

---

# 33. TIMESCALEDB HYPERTABLE

The SRS specifies:

```sql
SELECT create_hypertable(
    'inspection_logs',
    'timestamp',
    if_not_exists => TRUE
);
```



This allows time-oriented inspection queries to scale more naturally.

---

# 34. INDEXING

Recommended indexes:

```text
inspection_logs(timestamp)
inspection_logs(batch_id)
inspection_logs(severity)
inspection_logs(defect_class)
batch_records(line_id)
batch_records(supplier_code)
```

Composite examples:

```text
(batch_id, timestamp)
(defect_class, timestamp)
(severity, timestamp)
```

Indexes should be based on actual query patterns and validated using `EXPLAIN ANALYZE`.

---

# 35. DATABASE TRANSACTIONS

An inspection event should be processed transactionally.

Conceptually:

```text
BEGIN
   ↓
validate batch
   ↓
insert inspection
   ↓
insert defects
   ↓
update batch counters
   ↓
insert audit record
   ↓
COMMIT
```

If a critical database operation fails:

```text
ROLLBACK
```

Do not leave half-created inspection events.

---

# 36. FTR CALCULATION

The SRS defines:

```text
FTR =
((Ntotal - Nrejected) / Ntotal) × 100
```

The backend should calculate this from authoritative persisted inspection events rather than trusting a client-provided FTR value.

---

# 37. PPM CALCULATION

The SRS defines:

```text
PPM =
(Nrejected / Ntotal) × 1,000,000
```

The backend should calculate this from persisted production data.

---

# 38. WHY SERVER-SIDE CALCULATION MATTERS

The browser may display:

```text
FTR = 99.71%
```

but the backend should remain authoritative.

Otherwise:

```text
client says 99.71
server says 99.69
```

could create inconsistent production records.

The backend should therefore provide:

```text
authoritative batch metrics
```

---

# 39. QUALITY ANALYTICS SERVICE

Responsibilities:

- FTR
- PPM
- defect counts
- defect-class distribution
- severity distribution
- batch comparisons
- shift summaries
- line summaries
- supplier summaries

---

# 40. ROLLING METRICS

Support:

```text
current batch
last hour
current shift
today
last 24 hours
date range
```

The query layer should avoid repeatedly scanning the entire inspection table.

Use:

- indexes
- TimescaleDB time buckets
- continuous aggregates where justified
- caching where appropriate

---

# 41. TIMESCALEDB TIME BUCKETS

For hourly reporting:

```sql
time_bucket('1 hour', timestamp)
```

can aggregate inspection events.

Example concept:

```text
Hour
 ↓
Total inspected
Total rejected
PPM
FTR
```

---

# 42. CONTINUOUS AGGREGATES

Potential future optimization:

```text
hourly_quality_metrics
daily_quality_metrics
shift_quality_metrics
```

Use only after measuring actual query performance.

Do not introduce unnecessary database complexity for the MVP.

---

# 43. AUDIT SERVICE

The SRS requires tamper-proof audit treatment.

It specifies SHA-256 hashing for:

- defect logs
- severity classifications
- supervisor overrides.

The backend should centralize this functionality.

---

# 44. HASHING STRATEGY

For an event:

```text
canonical event data
       ↓
serialize deterministically
       ↓
SHA-256
       ↓
stored hash
```

Example:

```python
hashlib.sha256(
    canonical_json.encode("utf-8")
).hexdigest()
```

---

# 45. CANONICAL SERIALIZATION

Do not hash arbitrary JSON strings where key ordering can change.

Use deterministic serialization.

Conceptually:

```json
{
  "batch_id": "...",
  "defect_class": "scratches",
  "severity": "CRITICAL",
  "surface_area_mm2": 14.82
}
```

with deterministic:

- key ordering
- numeric representation
- encoding

---

# 46. AUDIT CHAIN

A stronger proposed architecture is a hash chain:

```text
Event 1
hash1
  ↓
Event 2 + hash1
hash2
  ↓
Event 3 + hash2
hash3
```

This makes later deletion/reordering easier to detect.

This is a proposed enhancement; the current SRS specifically requires SHA-256 hashing but does not mandate chained hashes.

---

# 47. AUDIT EVENTS

Record events such as:

```text
INSPECTION_RECORDED
REJECTION_ACTUATED
MANUAL_OVERRIDE
CALIBRATION_CHANGED
THRESHOLD_CHANGED
MODEL_CHANGED
USER_LOGIN
USER_ROLE_CHANGED
LINE_STOPPED
LINE_STARTED
```

---

# 48. MANUAL OVERRIDE AUDIT

A supervisor override should record:

```text
user
timestamp
inspection_id
original decision
override decision
reason
model version
configuration version
```

Never record only:

```text
override = true
```

---

# 49. AUTHENTICATION

The SRS requires JWT authentication for sensitive supervisor actions.

Recommended:

```text
username/password
       ↓
password hash verification
       ↓
JWT
       ↓
authenticated API requests
```

---

# 50. PASSWORD STORAGE

Never store plaintext passwords.

Recommended:

### Argon2id

Use a modern password hashing algorithm such as Argon2id.

The database stores:

```text
password_hash
```

not:

```text
password
```

---

# 51. JWT

JWT should contain only necessary claims.

Example:

```json
{
  "sub": "user-123",
  "role": "QA_SUPERVISOR",
  "station_scope": "MANESAR_PS04",
  "exp": 1790000000
}
```

Do not put sensitive production data inside the JWT.

---

# 52. ACCESS TOKEN LIFETIME

Use relatively short access-token lifetimes.

If refresh tokens are introduced, store/revoke them securely.

For an air-gapped industrial environment, token management should prioritize predictable operation and local authentication.

---

# 53. ROLE-BASED ACCESS CONTROL

The SRS defines:

- Line QC Inspector
- Plant QA Supervisor
- Tier-1 Supplier QA Representative
- System Administrator.

---

# 54. ROLE PERMISSIONS

### LINE_QC_INSPECTOR

Can:

- view live inspection
- view events
- review rejects
- perform permitted operational actions

Cannot:

- change calibration
- change model
- disable rejection

---

### QA_SUPERVISOR

Can additionally:

- adjust sensitivity
- calibration
- review metrics
- authorize overrides
- access reports

---

### SUPPLIER_QA

Can:

- view supplier records
- view permitted defect evidence
- view NCRs

Should be read-only.

---

### SYSTEM_ADMIN

Can:

- configure cameras
- manage models
- manage system configuration
- manage backups
- manage users

---

# 55. AUTHORIZATION FLOW

```text
Request
 ↓
JWT validation
 ↓
User identity
 ↓
Role
 ↓
Resource scope
 ↓
Permission
 ↓
Allow / Deny
```

Never rely on the frontend hiding a button as the security mechanism.

The backend must enforce permissions.

---

# 56. CALIBRATION SERVICE

The backend stores calibration configuration.

Example:

```json
{
  "camera_id": "CAM-01",
  "station_id": "STATION-MANESAR-PS04",
  "pixels_per_mm": 12.42,
  "effective_from": "2026-09-27T22:00:00Z"
}
```

The SRS requires supervisor authorization for modifying physical calibration thresholds.

---

# 57. CALIBRATION VERSIONING

Do not overwrite calibration without history.

Instead:

```text
Calibration v1
      ↓
Calibration v2
      ↓
Calibration v3
```

Each version should record:

```text
who
when
old value
new value
reason
```

---

# 58. MODEL METADATA SERVICE

The backend can maintain:

```text
model_version
model_hash
input_size
quantization
runtime
release_date
status
```

Example:

```text
FS-SEG-1.0.0
INT8
640×640
ACTIVE
```

The backend does not necessarily need to serve the model itself in the MVP; it can primarily manage metadata and deployment state.

---

# 59. IMAGE / EVIDENCE STORAGE

The SRS requires raw inspection frames and segmented evidence to be traceable, with `image_blob_uri` represented in the database.

Do not place large image binaries directly inside ordinary relational rows unless there is a compelling reason.

Recommended architecture:

```text
Database
   │
   └── image_blob_uri
            ↓
       Local object/file storage
```

---

# 60. AIR-GAPPED STORAGE

Because the system must operate without outbound Internet connectivity, evidence storage must be local.

Possible:

```text
/var/lib/fabriscan/evidence/
```

or an internal object-storage service.

Potential future technology:

### MinIO

if object-storage semantics become useful.

This is `[PROPOSED]`, not an SRS requirement.

---

# 61. IMAGE NAMING

Do not use arbitrary filenames.

Recommended:

```text
{plant}/{line}/{batch}/{date}/{inspection_id}.jpg
```

Example:

```text
MANESAR_PLANT_1/
LINE_04/
BATCH-STEEL-TATA-9941A/
2026-09-27/
e7b1c4a0....jpg
```

---

# 62. EVIDENCE TYPES

Potential evidence:

```text
RAW_FRAME
DEFECT_CROP
SEGMENTATION_MASK
ANNOTATED_FRAME
PLAYBACK_CLIP
```

The MVP may only require:

- raw frame
- defect crop
- mask

---

# 63. WEB SOCKET INDUSTRIAL INTERFACE

The SRS specifies:

```text
ws://:8000/ws/rejection-relay
```

for low-latency communication to actuator gateways.

---

# 64. REJECTION MESSAGE

Baseline:

```json
{
  "command": "TRIGGER_PNEUMATIC_EJECTOR",
  "line_id": "LINE_04",
  "duration_ms": 250,
  "timestamp_us": 1727475330124000
}
```

This is explicitly defined in the SRS.

---

# 65. INDUSTRIAL MESSAGE VALIDATION

Before sending:

```text
validate command
validate line
validate duration
validate authorization/state
validate connection
```

Do not allow arbitrary frontend clients to send:

```text
TRIGGER_PNEUMATIC_EJECTOR
```

without server-side authorization and safety checks.

---

# 66. ACTUATOR CONNECTION STATE

The backend should track:

```text
CONNECTED
DISCONNECTED
RECONNECTING
DEGRADED
FAULT
```

---

# 67. HEARTBEAT

The gateway connection should support a heartbeat.

Example:

```text
Backend → PING
Gateway → PONG
```

If heartbeat is lost:

```text
ACTUATOR_LINK_DEGRADED
```

This state should propagate to the frontend.

---

# 68. ACKNOWLEDGEMENT

A proposed stronger protocol:

```text
Backend
   ↓
TRIGGER
   ↓
Gateway
   ↓
ACK
```

The acknowledgement could contain:

```json
{
  "command_id": "...",
  "status": "ACCEPTED",
  "timestamp_us": 1727475330124000
}
```

This is not currently specified by the SRS and should be coordinated with the actual gateway implementation.

---

# 69. COMMAND ID

Every actuator command should have a unique ID.

Example:

```text
REJ-20260927-000184
```

This allows:

```text
trigger
ack
failure
retry
audit
```

to be correlated.

---

# 70. RETRY POLICY

Be extremely careful with retries.

A generic network request can often be retried.

A physical actuator command cannot necessarily be safely retried.

Example danger:

```text
TRIGGER
 ↓
network timeout
 ↓
retry
 ↓
second trigger
```

This could result in double actuation.

Therefore actuator commands need explicit idempotency/safety semantics.

---

# 71. PLC INTEGRATION

The SRS states that direct proprietary PLC firmware flashing is out of scope.

Interaction is through:

- WebSocket
- OPC-UA
- Modbus-TCP gateways.

The backend should therefore use an abstraction:

```text
ActuatorGateway
```

rather than coupling application code directly to one PLC vendor.

---

# 72. ACTUATOR ADAPTER

Example interface:

```python
class ActuatorGateway:
    async def connect(self):
        ...

    async def trigger_rejection(
        self,
        line_id: str,
        duration_ms: int
    ):
        ...

    async def health_check(self):
        ...
```

Potential implementations:

```text
WebSocketGateway
OpcUaGateway
ModbusTcpGateway
MockGateway
```

---

# 73. MOCK INDUSTRIAL GATEWAY

A mock gateway is essential for development.

It should simulate:

```text
connected
disconnected
slow response
timeout
ack
failure
```

This allows developers to test the backend without actual pneumatic hardware.

---

# 74. REJECTION SAFETY STATE MACHINE

Recommended:

```text
READY
  ↓
REJECTION_REQUESTED
  ↓
VALIDATING
  ↓
DISPATCHED
  ↓
ACKNOWLEDGED
  ↓
COMPLETED
```

Failure:

```text
DISPATCHED
   ↓
TIMEOUT
   ↓
ACTUATOR_FAULT
```

---

# 75. LINE STATE

Backend should maintain:

```text
RUNNING
WARNING
LINE_INTERRUPT_WARNING
STOPPED
MAINTENANCE
OFFLINE
```

The SRS explicitly requires `LINE_INTERRUPT_WARNING` when the visual sensor disconnects or FPS drops below 15.

---

# 76. FAIL-SAFE LOGIC

If:

```text
camera disconnected
```

or:

```text
FPS < 15
```

the backend/application state must become:

```text
LINE_INTERRUPT_WARNING
```

The purpose is to prevent uninspected panels from silently passing through.

---

# 77. IMPORTANT DISTINCTION

The backend should not independently infer camera health if the edge browser is the component that actually owns the camera.

Instead:

```text
Camera
 ↓
Edge Client
 ↓
Health Event
 ↓
Backend
 ↓
Line State
```

The backend becomes the authoritative state coordinator.

---

# 78. REPORT SERVICE

The report service generates:

- inspection reports
- batch reports
- supplier reports
- NCR reports
- debit-note PDFs

The SRS specifically defines:

```text
GET /api/v1/reports/non-conformance/{batch_id}
```

and requires a streamed PDF response.

---

# 79. NCR GENERATION

Trigger condition from the SRS:

```text
aggregate defect rate > 50 PPM
```

Then:

```text
Batch
 ↓
calculate defect rate
 ↓
>50 PPM
 ↓
generate NCR
 ↓
include evidence
 ↓
include vendor ID
 ↓
calculate debit recovery
```

The SRS defines this workflow explicitly.

---

# 80. NCR DATA

Recommended:

```text
debit_note_id
batch_id
supplier_code
defect_rate_ppm
threshold_ppm
penalty_amount
status
created_at
generated_by
pdf_uri
```

---

# 81. DEBIT CALCULATION

The SRS says the PDF should contain calculated debit recovery amounts but does not define the exact financial formula.

Therefore:

> The actual debit calculation formula must be provided by the business/finance requirements before implementation.

Do not invent a financial penalty formula in backend code.

---

# 82. PDF GENERATION

Potential Python libraries:

### ReportLab

for deterministic server-side PDF generation.

Possible structure:

```text
NCR PDF
├── Header
├── Supplier
├── Batch
├── Line
├── Defect Summary
├── Defect Images
├── PPM
├── Threshold
├── Debit Amount
├── Evidence
└── Approval / Audit
```

---

# 83. REPORT SECURITY

Generated reports may contain sensitive supplier/production information.

Use authorization checks before serving.

Example:

```text
Supplier QA
    ↓
only own supplier batches

Plant QA
    ↓
authorized plant scope

Admin
    ↓
broader access
```

---

# 84. API ERROR MODEL

All API errors should have a consistent structure.

Example:

```json
{
  "error": {
    "code": "BATCH_NOT_FOUND",
    "message": "The requested batch does not exist.",
    "request_id": "req_12345"
  }
}
```

Never return inconsistent error formats from different endpoints.

---

# 85. HTTP STATUS CODES

Use standard meanings.

```text
200 OK
201 Created
204 No Content
400 Bad Request
401 Unauthorized
403 Forbidden
404 Not Found
409 Conflict
422 Validation Error
429 Too Many Requests
500 Internal Server Error
503 Service Unavailable
```

---

# 86. REQUEST CORRELATION

Every request should have:

```text
request_id
```

Example:

```text
X-Request-ID
```

Log it with every backend operation.

This allows:

```text
Frontend error
 ↓
request ID
 ↓
backend logs
 ↓
database event
 ↓
industrial event
```

to be correlated.

---

# 87. STRUCTURED LOGGING

Use structured JSON logs.

Example:

```json
{
  "timestamp": "2026-09-27T22:15:30Z",
  "level": "INFO",
  "service": "inspection-api",
  "request_id": "req-123",
  "inspection_id": "abc",
  "event": "INSPECTION_RECORDED"
}
```

---

# 88. LOG LEVELS

Use:

```text
DEBUG
INFO
WARNING
ERROR
CRITICAL
```

Production should avoid uncontrolled DEBUG logging.

---

# 89. NEVER LOG

Do not log:

- passwords
- JWT secrets
- private keys
- full authentication tokens
- unnecessary sensitive supplier information

---

# 90. HEALTH ENDPOINTS

Recommended:

```text
GET /health/live
GET /health/ready
GET /health/database
GET /health/industrial
```

### Liveness

Is the process alive?

### Readiness

Can the service actually handle requests?

---

# 91. SYSTEM HEALTH

Return:

```json
{
  "api": "healthy",
  "database": "healthy",
  "actuator": "connected",
  "storage": "healthy"
}
```

The frontend can consume this for the system-health screen.

---

# 92. AVAILABILITY

The SRS requires:

```text
99.95%
```

backend logging/analytics availability during active shift hours.

This implies the deployment must consider:

- process supervision
- automatic restart
- database availability
- disk capacity
- log rotation
- health monitoring
- backup/recovery

---

# 93. DOCKER

The SRS specifies Docker Engine 24+ on Ubuntu 22.04 LTS.

Recommended containers:

```text
fabriscan-api
fabriscan-db
fabriscan-worker
fabriscan-gateway
```

For the MVP, fewer containers may be preferable.

---

# 94. DOCKER COMPOSE

Development topology:

```yaml
services:

  api:
    build: .
    ports:
      - "8000:8000"

  db:
    image: timescale/timescaledb:latest-pg15
```

The exact image version must be pinned before production deployment.

Do not use uncontrolled `latest` tags in production.

---

# 95. ENVIRONMENT VARIABLES

Use environment configuration.

Example:

```text
DATABASE_URL
JWT_SECRET
JWT_EXPIRATION
LOG_LEVEL
EVIDENCE_PATH
ACTUATOR_WS_URL
MODEL_REGISTRY_PATH
```

Never commit secrets to Git.

---

# 96. CONFIGURATION MANAGEMENT

Separate:

```text
development
testing
production
```

Example:

```text
.env.development
.env.test
.env.production
```

Production secrets should ideally be injected by the deployment environment rather than committed files.

---

# 97. AIR-GAPPED OPERATION

The SRS explicitly requires deterministic operation in an isolated factory LAN without outbound Internet connectivity.

Therefore:

### Backend must not depend on:

- cloud authentication
- cloud database
- cloud object storage
- external APIs
- external CDN
- Internet DNS
- external telemetry

---

# 98. LOCAL NETWORK ARCHITECTURE

Example:

```text
                 FACTORY LAN
                     │
       ┌─────────────┼─────────────┐
       │             │             │
       ▼             ▼             ▼
   Edge Client     Backend      PLC Gateway
       │             │             │
       │             ▼             │
       │          TimescaleDB      │
       │                           │
       └───────────────┬───────────┘
                       ▼
                  Local Network
```

No Internet connection is required for core operation.

---

# 99. NETWORK PORTS

Example proposed allocation:

```text
8000  → FastAPI
5432  → PostgreSQL
```

The actual production port configuration should be finalized with plant IT/OT requirements.

Only necessary ports should be exposed.

---

# 100. DATABASE SECURITY

The database should not be exposed directly to operator devices.

Preferred:

```text
Browser
  ↓
FastAPI
  ↓
PostgreSQL
```

not:

```text
Browser
  ↓
PostgreSQL
```

---

# 101. DATABASE BACKUPS

The backend should support:

- scheduled PostgreSQL backups
- configuration backups
- report/evidence backup
- model metadata backup

Backup frequency must be defined according to plant operational requirements.

---

# 102. BACKUP STRATEGY

Minimum concept:

```text
Database
   ↓
Local backup
   ↓
Factory backup storage
```

If permitted:

```text
Primary
  ↓
Secondary storage
```

Do not rely on the application server's disk as the only copy.

---

# 103. REST ENDPOINT INVENTORY

Recommended API:

```text
POST   /api/v1/auth/login

GET    /api/v1/lines
GET    /api/v1/lines/{line_id}

GET    /api/v1/batches
POST   /api/v1/batches
GET    /api/v1/batches/{batch_id}
POST   /api/v1/batches/{batch_id}/close

POST   /api/v1/inspections/record
GET    /api/v1/inspections
GET    /api/v1/inspections/{inspection_id}

GET    /api/v1/metrics/batch/{batch_id}
GET    /api/v1/metrics/line/{line_id}

GET    /api/v1/reports/non-conformance/{batch_id}

GET    /api/v1/calibration/{camera_id}
PUT    /api/v1/calibration/{camera_id}

GET    /api/v1/models
GET    /api/v1/system/health
```

Only the endpoints explicitly defined in the SRS should be treated as existing; the remainder are proposed API expansion.

---

# 104. WEBSOCKET ENDPOINTS

Primary:

```text
/ws/rejection-relay
```

Potential future:

```text
/ws/system-events
/ws/line-status
/ws/inspection-events
```

The latter should be added only if the frontend requires server-pushed events beyond the actuator path.

---

# 105. DATABASE CONNECTION POOLING

Use SQLAlchemy's connection pool.

Do not open a new database connection for every request.

Monitor:

```text
pool size
checked-out connections
waiting requests
connection errors
```

---

# 106. TRANSACTION BOUNDARIES

Keep transactions short.

Bad:

```text
BEGIN
 ↓
generate PDF
 ↓
process images
 ↓
external network call
 ↓
COMMIT
```

Better:

```text
BEGIN
 ↓
database writes
 ↓
COMMIT

then:

background processing
```

This reduces database lock duration.

---

# 107. BACKGROUND JOBS

Potential jobs:

```text
PDF generation
image processing
report generation
cleanup
aggregation
backup
```

A background worker can handle these.

Possible technology:

### Celery + Redis

However, introducing Redis/Celery increases infrastructure complexity.

For the initial system, prefer simpler FastAPI background processing or a lightweight worker where the workload allows it.

Do not introduce a distributed queue merely because it is fashionable.

---

# 108. REPORT GENERATION SHOULD NOT BLOCK API

If PDF generation becomes expensive:

```text
POST /report
       ↓
job created
       ↓
202 Accepted
       ↓
worker generates PDF
       ↓
status = READY
```

For the current SRS's direct streamed-report endpoint, synchronous generation may be acceptable initially if report sizes remain small.

---

# 109. CONCURRENCY

Inspection ingestion should be designed to handle multiple edge clients.

Potential topology:

```text
Line 01 ─┐
Line 02 ─┤
Line 03 ─┼──► FastAPI
Line 04 ─┤
Line N  ─┘
```

Do not store inspection state only in process memory.

The database should remain authoritative for persisted records.

---

# 110. MULTI-STATION SUPPORT

Each station should identify itself:

```text
station_id
```

Example:

```text
STATION-MANESAR-PS04
```

This allows:

```text
plant
 ↓
line
 ↓
station
 ↓
camera
 ↓
batch
 ↓
inspection
```

---

# 111. DATA RETENTION

Retention policy must be explicitly defined.

Possible categories:

```text
inspection metadata
defect images
audit records
reports
system logs
```

Do not automatically delete production evidence merely because database retention exists.

Retention requirements should come from plant quality/legal requirements.

---

# 112. EVIDENCE CLEANUP

If evidence storage becomes large, implement controlled retention:

```text
active evidence
 ↓
archival
 ↓
approved deletion
```

Deletion itself should be auditable.

---

# 113. SUPPLIER PORTAL

The backend can expose supplier-specific views.

Supplier should only see authorized records:

```text
Supplier A
 ↓
Supplier A batches
 ↓
Supplier A defects
 ↓
Supplier A NCRs
```

Never expose another supplier's records through an unscoped batch query.

---

# 114. QUERY SCOPING

Every supplier-facing query should enforce supplier scope server-side.

Bad:

```text
GET /batches/{batch_id}
```

with no authorization check.

Better:

```text
verify user supplier
verify batch.supplier_id
then return
```

---

# 115. API PAGINATION

Inspection-history endpoints must be paginated.

Do not return:

```text
50,000 inspection records
```

in one response.

Use:

```text
limit
cursor
```

or:

```text
page
page_size
```

Cursor pagination is preferable for large time-series datasets.

---

# 116. FILTERING

Support:

```text
batch_id
line_id
station_id
defect_class
severity
rejected
start_time
end_time
```

---

# 117. SORTING

Default:

```text
timestamp DESC
```

so newest events appear first.

---

# 118. API DOCUMENTATION

FastAPI automatically provides OpenAPI documentation.

Development:

```text
/docs
```

and:

```text
/openapi.json
```

Production exposure should be controlled according to plant security requirements.

---

# 119. CONTRACT TESTING

Frontend and backend should share an API contract.

Test:

```text
request
 ↓
validation
 ↓
response schema
```

against OpenAPI.

This reduces frontend/backend integration errors.

---

# 120. SECURITY HEADERS

The backend should configure appropriate security headers.

Examples include:

- content security policy where applicable
- frame protection
- MIME sniffing protection
- secure cookie policies if cookies are used

Exact policy should be aligned with the deployment architecture.

---

# 121. CORS

Because the system is air-gapped, CORS should be restrictive.

Do not use:

```text
allow_origins=["*"]
```

in production.

Only explicitly trusted frontend origins should be permitted.

---

# 122. RATE LIMITING

Industrial clients generally do not need Internet-scale rate limiting.

However, protect expensive endpoints such as:

- authentication
- report generation
- search
- administrative operations

against accidental request storms.

---

# 123. INPUT SANITIZATION

Never trust:

- batch IDs
- station IDs
- supplier IDs
- file names
- query parameters
- report parameters

Use validation and parameterized database queries.

---

# 124. FILE UPLOAD SECURITY

If image upload is supported:

- validate MIME type
- validate file signature
- enforce size limits
- generate server-side filenames
- never trust user-provided paths
- prevent path traversal
- store outside executable directories

---

# 125. DATABASE CONSTRAINTS

Use database-level constraints for:

```text
NOT NULL
CHECK
UNIQUE
FOREIGN KEY
PRIMARY KEY
```

Example:

```sql
CHECK (surface_area_mm2 >= 0)
```

Do not depend exclusively on Pydantic validation.

---

# 126. ENUMS

Recommended enums:

```text
Severity
InspectionStatus
LineStatus
UserRole
DefectClass
BatchStatus
RejectionStatus
AuditEventType
```

This prevents arbitrary strings from spreading throughout the system.

---

# 127. CONFIGURATION VERSIONING

Configuration changes should have versions.

Examples:

```text
calibration v4
threshold configuration v2
model configuration v7
```

An inspection should be traceable to the configuration under which it was evaluated.

---

# 128. SYSTEM CONFIGURATION

Potential settings:

```text
confidence_threshold
iou_threshold
mask_threshold
major_defect_count
line_interrupt_fps
rejection_duration
```

The exact configurable set should be controlled by role and validated.

---

# 129. CONFIGURATION CHANGE AUDIT

Every critical configuration change should create:

```text
audit event
```

containing:

```text
user
old value
new value
timestamp
reason
```

---

# 130. ACTUATOR CONFIGURATION

Never allow a browser to directly choose arbitrary:

```text
duration_ms
```

for a pneumatic ejector.

The backend/gateway should enforce safe configured bounds.

For example:

```text
configured_min_duration
configured_max_duration
```

The exact safety limits must come from the industrial-control specification.

---

# 131. COMMAND AUTHORIZATION

Before rejection command:

```text
line exists?
 ↓
line active?
 ↓
gateway connected?
 ↓
command valid?
 ↓
system permitted?
 ↓
send
```

---

# 132. INDUSTRIAL FAIL-SAFE

If the backend loses actuator connectivity:

```text
ACTUATOR LINK LOST
```

The system must not silently report:

```text
REJECTION SUCCESSFUL
```

A command should only be marked successfully actuated when the actual protocol provides sufficient confirmation.

---

# 133. IMPORTANT ARCHITECTURAL POINT

The backend should not become a bottleneck for the AI inference loop.

The SRS's 80 ms end-to-end requirement includes only a very small communication budget for the rejection path.

Therefore:

```text
AI decision
   ↓
critical decision
   ↓
low-latency actuator path
```

must remain lightweight.

Heavy operations such as:

- PDF generation
- image archival
- analytics
- report generation

must not block the rejection path.

---

# 134. CRITICAL PATH VS ASYNC PATH

### Critical path

```text
AI result
 ↓
decision
 ↓
WebSocket
 ↓
gateway
```

### Asynchronous path

```text
AI result
 ↓
database
 ↓
analytics
 ↓
image storage
 ↓
reporting
```

This separation is one of the most important backend architectural decisions.

---

# 135. EVENT-DRIVEN INTERNAL DESIGN

An inspection can conceptually generate:

```text
InspectionRecorded
      │
      ├── UpdateBatchMetrics
      ├── WriteAudit
      ├── StoreEvidence
      ├── UpdateDashboard
      └── EvaluateSupplierThreshold
```

The critical actuation decision should occur before expensive asynchronous processing.

---

# 136. SUPPLIER THRESHOLD SERVICE

After batch metrics update:

```text
PPM > 50
   ↓
mark batch non-conforming
   ↓
create NCR job
```

The threshold itself should be configuration.

The current SRS defines 50 PPM as the triggering threshold.

---

# 137. NON-CONFORMANCE LIFECYCLE

Recommended:

```text
DETECTED
   ↓
QUALIFIED
   ↓
NCR_GENERATING
   ↓
GENERATED
   ↓
REVIEWED
   ↓
CLOSED
```

This is a proposed workflow; exact plant QA statuses must be confirmed.

---

# 138. OBSERVABILITY

The backend should expose:

```text
request latency
database latency
inspection ingestion rate
WebSocket latency
actuator latency
error rate
CPU
RAM
disk
database size
```

---

# 139. PERFORMANCE METRICS

Important backend metrics:

```text
API p50 latency
API p95 latency
API p99 latency
DB query latency
inspection events/sec
WebSocket dispatch latency
rejection command latency
report generation time
```

---

# 140. DATABASE MONITORING

Monitor:

```text
connection count
slow queries
disk usage
table growth
hypertable chunks
index size
dead tuples
vacuum health
```

---

# 141. LOG ROTATION

Production logs must not consume the entire disk.

Use bounded rotation.

Example policy:

```text
max file size
max number of files
retention days
```

---

# 142. DISK SAFETY

The backend should monitor evidence storage.

If disk reaches a critical threshold:

```text
STORAGE_WARNING
```

If evidence cannot be persisted:

```text
EVIDENCE_STORAGE_FAILURE
```

Do not silently continue as if audit requirements are satisfied.

---

# 143. DATABASE MIGRATION SAFETY

Before production migration:

```text
backup
 ↓
migration
 ↓
schema validation
 ↓
health check
```

Never blindly run destructive migrations on production.

---

# 144. TESTING STRATEGY

Backend tests should include:

### Unit tests

- business logic
- validation
- calculations

### Integration tests

- PostgreSQL
- TimescaleDB
- API
- WebSocket

### Security tests

- JWT
- RBAC
- scope isolation

### Industrial tests

- gateway
- timeout
- duplicate command
- reconnect

### Performance tests

- concurrent inspection ingestion
- database queries
- WebSocket latency

---

# 145. TEST DATABASE

Use an isolated test PostgreSQL/TimescaleDB instance.

Never run automated tests against the production database.

---

# 146. INDUSTRIAL MOCK TESTS

Example:

```text
Mock Gateway
 ↓
accept trigger
 ↓
return ACK
```

Then test:

```text
timeout
disconnect
invalid ACK
duplicate command
```

---

# 147. API TEST EXAMPLE

Test:

```text
POST /api/v1/inspections/record
```

with:

```text
valid request → 201
invalid batch → 404
invalid defect class → 422
missing token → 401
unauthorized role → 403
duplicate event → appropriate idempotent response
```

---

# 148. RBAC TEST MATRIX

| Action | Inspector | Supervisor | Supplier | Admin |
|---|---:|---:|---:|---:|
| View inspection | Yes | Yes | Scoped | Yes |
| Manual override | Limited | Yes | No | Yes |
| Calibration | No | Yes | No | Yes |
| Model config | No | Limited | No | Yes |
| User management | No | No | No | Yes |
| Supplier reports | Scoped | Yes | Scoped | Yes |

Exact permissions should be finalized with the product/operations team.

---

# 149. DATABASE TEST DATA

Use realistic synthetic data:

```text
Plant
Lines
Stations
Suppliers
Batches
Inspections
Defects
NCRs
Users
Audit events
```

Do not use random meaningless records for performance testing.

---

# 150. DEPLOYMENT TO FACTORY

Proposed deployment:

```text
Ubuntu 22.04
      ↓
Docker Engine
      ↓
FabriScan containers
      ↓
Factory LAN
```

The SRS explicitly establishes Ubuntu 22.04 LTS + Docker Engine 24+.

---

# 151. PRODUCTION DEPLOYMENT

At minimum:

```text
API container
Database
Evidence storage
Industrial gateway connection
```

Optional worker container if asynchronous workloads require it.

---

# 152. STARTUP ORDER

Recommended:

```text
Database
   ↓
Database migration/validation
   ↓
Backend
   ↓
Health check
   ↓
Industrial gateway
   ↓
Frontend clients
```

---

# 153. SHUTDOWN ORDER

For controlled maintenance:

```text
Stop new inspections
   ↓
finish active requests
   ↓
close/flush database transactions
   ↓
disconnect gateway
   ↓
shutdown API
```

---

# 154. GRACEFUL RESTART

Backend restarts should not corrupt persisted inspection data.

The frontend should detect:

```text
backend unavailable
```

then reconnect automatically.

---

# 155. BACKEND STATE RECOVERY

After restart:

```text
load active line configuration
load active batch
load current calibration
load active model metadata
reconnect actuator
```

Do not rely on in-memory state surviving process restarts.

---

# 156. CLOCK SYNCHRONIZATION

Accurate timestamps are important.

The deployment should use a reliable local time source.

In an air-gapped factory, time synchronization may be provided by the plant's internal infrastructure.

The backend should detect gross clock anomalies.

---

# 157. DATA CONSISTENCY

For every inspection:

```text
inspection
 ↓
batch
 ↓
line
 ↓
station
```

must resolve consistently.

An inspection referencing a nonexistent batch must not be accepted as a normal production event.

---

# 158. DATABASE AUTHORITATIVENESS

The backend should be authoritative for:

- batch state
- historical inspection records
- FTR
- PPM
- supplier metrics
- audit history

The browser should not be authoritative for these values.

---

# 159. FRONTEND/BACKEND CONTRACT

Frontend requests:

```text
GET /api/v1/batches/BATCH-123
```

Backend returns:

```json
{
  "batch_id": "BATCH-123",
  "supplier_code": "SUP-001",
  "total_inspected": 4812,
  "total_defects": 14,
  "ftr": 99.71,
  "ppm": 2909
}
```

The exact additional endpoints are proposed, while the SRS already establishes the underlying metrics and inspection API concepts.

---

# 160. BACKEND DEFINITION OF DONE

The backend should be considered complete only when:

### API

- versioned API exists
- request validation exists
- response schemas exist
- errors are standardized
- OpenAPI is generated

### Database

- PostgreSQL 15 works
- TimescaleDB works
- hypertable exists
- migrations exist
- indexes are validated
- backups work

### Inspection

- edge results can be ingested
- events are persisted
- duplicate events are controlled
- FTR is calculated
- PPM is calculated

### Security

- JWT authentication works
- RBAC works
- supervisor-only actions are enforced
- passwords are securely hashed
- audit events are recorded

### Industrial

- WebSocket gateway works
- actuator commands are validated
- connection health is monitored
- failure states are handled
- command correlation exists

### Reporting

- NCR generation works
- PDF contains required evidence
- supplier scope is enforced
- reports are auditable

### Reliability

- service restarts cleanly
- database recovers
- logs rotate
- disk health is monitored
- system can operate air-gapped

---

# 161. FINAL BACKEND ARCHITECTURE

The complete backend should conceptually look like:

```text
                         FABRISCAN BACKEND
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                 │
              ▼                 ▼                 ▼
          REST API          WebSocket          Auth/RBAC
              │                 │                 │
              └────────────┬────┴─────────────────┘
                           │
                           ▼
                     SERVICE LAYER
                           │
        ┌──────────────────┼───────────────────┐
        │                  │                   │
        ▼                  ▼                   ▼
 Inspection            Quality              Supplier
 Service               Analytics             Service
        │                  │                   │
        └──────────────┬───┴───────────────────┘
                       │
                       ▼
                  DATA LAYER
                       │
            ┌──────────┴──────────┐
            │                     │
            ▼                     ▼
       PostgreSQL            TimescaleDB
            │                     │
            └──────────┬──────────┘
                       │
                       ▼
                  AUDIT / EVIDENCE
                       │
          ┌────────────┴─────────────┐
          │                          │
          ▼                          ▼
     SHA-256 Audit              Image Storage
          │
          ▼
                    REPORTING
                       │
                       ▼
                 NCR / Debit Note

                       │
                       ▼
              INDUSTRIAL GATEWAY
                       │
            ┌──────────┼──────────┐
            ▼          ▼          ▼
         WebSocket   OPC-UA    Modbus-TCP
            │
            ▼
           PLC
            │
            ▼
      Pneumatic Ejector
```

---

# 162. FINAL SYSTEM PRINCIPLE

The backend should **not become a giant application that does everything**.

Its job is to provide a controlled boundary between:

```text
AI / Computer Vision
        ↓
Production Data
        ↓
Human Operators
        ↓
Industrial Controls
```

The most important architectural separation is:

```text
REAL-TIME PATH
AI → Decision → Actuator

DATA PATH
AI → Database → Analytics → Reports

CONTROL PATH
User → Auth → Backend → Configuration

AUDIT PATH
Action → SHA-256 → Audit Trail
```

These paths should be designed independently but correlated through shared IDs.

---

# 163. FINAL ENGINEERING PRINCIPLE

FabriScan's backend should ultimately guarantee four things:

### 1. The system knows what happened.

Through persistent inspection events.

### 2. The system knows why it happened.

Through model/configuration/calibration metadata.

### 3. The system knows who changed what.

Through JWT/RBAC and audit records.

### 4. The system can connect the software decision to the physical action.

Through the industrial gateway and rejection-event lifecycle.

Therefore the backend is not simply:

> **“FastAPI + PostgreSQL.”**

It is the **traceability, coordination, security, persistence and industrial-integration layer of FabriScan**.

Its core chain is:

```text
EDGE AI RESULT
      ↓
VALIDATE
      ↓
PERSIST
      ↓
CALCULATE
      ↓
AUDIT
      ↓
ACTUATE
      ↓
REPORT
      ↓
TRACE
```

That is the backend foundation for the FabriScan system.
