# FleetMX — Standing Rules for All Tasks

## Source of Truth

- The canonical PRD is `.context/FleetMX_PRD_v2.0.md`. All implementation decisions must trace back to it.
- Section 19 (Open Questions Log) decisions, once resolved, override the PRD's default recommendations.

---

## RBAC Matrix (Section 7)

Every API endpoint, UI route, and data query **must** enforce the following default role-permission matrix. Roles are tenant-scoped entities (not hardcoded enums). The matrix below is the **default system role template** shipped at MVP.

| Module / Action | Driver | Admin | Accounts | Manager | SuperAdmin (tenant) |
|---|---|---|---|---|---|
| Vehicle: Create/Edit | – | C/U | R | R | R |
| Vehicle: View | Own assigned | All (tenant) | All (tenant) | All (tenant) | All (tenant) |
| Trip Log: Create | C (own) | R | R | R | R |
| Fuel Entry: Create | C (own) | R | R (approve) | R | R |
| Maintenance: Schedule | – | C/U | R | R | R |
| Compliance: Manage | View own status | C/U | R | R | R |
| Cost/TCO Dashboard | – | R | C/U (record costs) | R | R |
| Disposal: Request | – | C (request) | R | Approve/Reject | R |
| User & Role Management | – | – | – | – | C/U/D |
| System Configuration | – | – | – | – | C/U |
| Audit Log: View | – | – | – | View own team | Full |
| Notifications config | – | – | – | – | C/U |

*(C = Create, R = Read, U = Update, D = Delete; blank/– = no access)*

### Enforcement Rules

1. **API Gateway (Kong):** coarse-grained role check on every request.
2. **Microservice layer:** fine-grained attribute check (e.g., Driver can only read/write *their own* Trip/Fuel records).
3. **Database layer (Postgres RLS):** row-level security policies scoped by `TenantID` as defense-in-depth.
4. RBAC must be tested for **both allowed AND denied** role attempts per Section 16.3.

---

## MoSCoW Priorities (Section 8)

Priority tags on every requirement are **binding scope for the phase indicated**. Do NOT:

- Silently implement `SHOULD` / `COULD` items inside an MVP sprint without confirming with Section 5's phase gating.
- Promote a `WON'T-now` item into current scope without explicit product owner approval.
- Defer a `MUST` item without updating the implementation plan and getting approval.

### MVP (`MUST`) Scope Summary

- Vehicle acquisition & lifecycle (FR-VA-01 through FR-VA-03)
- Preventative maintenance scheduling & reminders (FR-PM-01 through FR-PM-04)
- Compliance & licensing tracking with proactive alerts (FR-CL-01 through FR-CL-04)
- Manual trip/fuel entry with photo + basic anomaly flags (FR-TF-01 through FR-TF-05)
- Basic TCO dashboard, single-step disposal approval (FR-TCO-01 through FR-TCO-03 basic)
- User/Role/Tenant management, core RBAC (FR-UM-01)
- Email notifications + in-app notification center (FR-NT-01, FR-NT-02)
- Immutable audit logging (FR-AU-01)
- Document upload/versioning (FR-DM-01)
- Per-role dashboards (FR-DB)

### Phase 2 (`MUST Phase 2` / `SHOULD`)

- Full Temporal workflow engine (FR-WF-01, FR-WF-02)
- Custom roles & granular permissions (FR-UM-02)
- Tenant provisioning & billing (FR-UM-03)
- SMS/Push notifications
- Document OCR/IDP (FR-DM-02)
- SSO federation via Keycloak
- CSV bulk import (FR-VA-04, raise to MUST if pilot has >50 vehicles)

### Phase 3 (`WON'T-now`)

- Telematics integration (FR-TF-06)
- Predictive maintenance (ML)
- EV fleet support (ChargingSession)
- Fuel-card provider integrations
- ML fraud/anomaly detection
- Public API & white-labeling

---

## Multi-Tenancy (Section 4.1)

- Every table **must** carry a `TenantID` column.
- `TenantID` is extracted from the JWT claim — never accepted as a client-supplied parameter.
- Postgres Row-Level Security (RLS) policies enforce tenant isolation at the DB layer.

---

## Audit Trail (Section 8.9, FR-AU-01)

- Every state-changing action must produce an `AuditLog` entry (actor, action, entity type/ID, before/after state JSONB, timestamp, IP address).
- `AuditLog` is **append-only**: no UPDATE/DELETE grants at the DB role level.
- Audit writes are guaranteed via Kafka event bus (not synchronous SDK calls that can be skipped).

---

## Data Model (Section 11)

- Section 11 of the PRD is the source of truth for schema generation.
- Use PostgreSQL + PostGIS (pending Question 5 confirmation).
- UUID primary keys on all entities.
- `Trip`/`Fuel` tables partitioned by `TenantID` + time (highest write volume).

---

## API Design (Section 12)

- REST over HTTPS, versioned: `/api/v1/...`
- Auth: `Authorization: Bearer <JWT>` issued by Keycloak.
- Pagination: cursor-based for all list endpoints.
- File uploads: pre-signed S3 URLs (never proxy through API layer).

---

## Acceptance Criteria = Test Cases (Section 16.3)

Given/When/Then acceptance criteria in Section 8 must be converted 1:1 into automated test cases. A requirement is "done" only when:

1. Acceptance criteria pass as automated tests.
2. `AuditLog` entry is verified for any state-changing action.
3. RBAC is verified (both allowed and denied role attempts).
4. Offline/sync and tenant-isolation implications have been explicitly considered.
