# Product Requirements Document (PRD)
# FleetMX — Fleet Management Platform

## Version 2.0 — Full Industry-Standard PRD (derived from and superseding v1.0 concept note)

---

## 0. Document Control & How to Use This Document

| Field | Value |
|---|---|
| Product Name | FleetMX — Fleet Management Platform |
| Document Version | 2.0 |
| Status | **Draft — Pending Stakeholder Sign-off on Section 4 (Decisions Required)** |
| Prepared By | Senior Product/Architecture/UX/QA function (AI-assisted), derived from source concept note authored by Manish Godse, 14-Jul-2026 |
| Date | 04-Aug-2026 |
| Source Input | `Fleet_Management_System_Ver1_0.pdf` (v1.0, one-page-per-module concept note) |
| Audience | Engineering (human + AI coding agents), QA, UX, Product, Compliance/Legal, Executive Sponsors |

**How to use this document if you are an AI coding agent implementing this system:**

1. Do **not** begin implementation until every item in **Section 4 (Critical Assumptions, Gaps & Recommendations)** is either accepted as-written or overridden by an explicit human decision recorded in **Section 19 (Open Questions Log)**. Several assumptions (multi-tenancy model, telematics vs. manual logging, cloud provider) materially change the data model and service boundaries — building against the wrong one is expensive to reverse.
2. Treat **MoSCoW priority tags** (`MUST` / `SHOULD` / `COULD` / `WON'T-now`) on every requirement as binding scope for the phase indicated. Do not silently implement `SHOULD`/`COULD` items inside an MVP sprint without confirming with Section 5's phase gating.
3. Acceptance criteria are written in Given/When/Then form specifically so they can be converted 1:1 into automated test cases. Treat them as the definition of "done," not as illustrative prose.
4. The data model in Section 11 is the source of truth for schema generation — it deliberately expands on and corrects gaps in the v1.0 source document (see Section 4).
5. Where this document says "Decision Required," that is a hard stop, not a suggestion.

**What changed vs. the v1.0 source note, and why:** the original document is a solid *concept outline* (modules, rough roles, a stack wishlist) but is not implementation-ready — it has no success metrics, no explicit multi-tenancy model, no data-integrity strategy for self-reported mileage/fuel, inconsistent cloud vendor references, and several entities referenced in prose (AuditLog, Settings, Workflow, Policy, Role) that never appear in its own database entity table. This PRD keeps every module and role from v1.0, keeps the stated tech stack as the default, and layers in the missing product/architecture rigor. Section 4 documents every material change with rationale.

---

## 1. Executive Summary

FleetMX is a B2B SaaS platform that lets organizations that own or operate vehicle fleets (logistics companies, corporate transport, service fleets, government/PSU vehicle pools) manage the full vehicle lifecycle — acquisition, compliance, preventative maintenance, trip/fuel tracking, cost accounting, and disposal — through role-specific web and mobile experiences, with centralized governance, auditability, and analytics for fleet owners and finance stakeholders.

The platform targets five user roles (Driver, Admin, Accounts, Manager, SuperAdmin) working across a mobile app (Driver) and a web app (Admin/Accounts/Manager/SuperAdmin), backed by a microservices architecture with a workflow engine for maker-checker-reviewer approvals and an immutable audit trail for compliance-sensitive actions.

This version of the PRD converts the original concept note into an implementation-ready specification: it adds success metrics, a phased MVP→GA roadmap, a corrected and expanded data model, non-functional requirements with concrete targets, security/compliance requirements (including India's DPDP Act 2023, given the RTO/INR-specific framing of the source), and a QA strategy — while explicitly flagging and resolving structural gaps in the original scope (see Section 4).

---

## 2. Problem Statement & Business Justification

Fleet-operating organizations commonly manage vehicle acquisition, compliance renewals, maintenance schedules, fuel spend, and disposal decisions across **disconnected spreadsheets, paper logs, and ad hoc WhatsApp/email threads**. This creates four recurring, quantifiable failure modes that FleetMX is built to eliminate:

| Problem | Consequence | Who feels it |
|---|---|---|
| Compliance renewals (registration, insurance, emissions) tracked manually | Fines, vehicle impoundment, uninsured-driving liability | Admin, Compliance/Legal, Manager |
| No systematic preventative maintenance | Unplanned breakdowns, higher lifetime repair cost, driver downtime | Driver, Manager, Accounts |
| Fuel and mileage self-reported with no verification | Fuel-card/fuel-bill fraud, inaccurate cost-per-km, disputed reimbursements | Accounts, Manager |
| Cost data (purchase, maintenance, insurance, fuel) siloed across teams | No real time-of-ownership visibility → vehicles held/disposed at the wrong time | Manager, Accounts, SuperAdmin |

**Business value hypothesis:** centralizing these workflows with automated reminders, role-based approvals, and a unified cost ledger reduces compliance penalties, reduces unplanned downtime, improves fuel-cost accuracy, and gives finance/ops leadership a real-time total-cost-of-ownership (TCO) view to drive better fleet renewal/disposal timing decisions.

---

## 3. Goals, Objectives & Success Metrics

### 3.1 Core Objectives (carried over and sharpened from v1.0)

1. Capture and maintain a complete, auditable vehicle acquisition-to-retirement record.
2. Automate preventative maintenance scheduling and reminders (mileage- or time-based).
3. Track driver licensing/compliance status and vehicle registration/insurance/emissions compliance, with proactive renewal alerts.
4. Monitor fuel usage, spend, and (where instrumented) route/utilization efficiency.
5. Provide a real-time, consolidated TCO view per vehicle and fleet-wide, with governed disposal workflow.
6. Provide role-specific dashboards for Driver, Admin, Accounts, Manager, SuperAdmin.
7. Provide an immutable audit trail for every state-changing action for compliance/audit readiness.

### 3.2 Success Metrics (net-new — not present in v1.0; **required before MVP sign-off**)

> **Decision Required:** the numeric targets below are proposed defaults based on industry benchmarks for fleet-management SaaS. Product/Exec sponsor must confirm actual targets before GA, ideally against a pilot customer baseline.

| Metric | Baseline (pre-FleetMX, assumed) | MVP Target (90 days post-launch) | GA Target (12 months) |
|---|---|---|---|
| Compliance items lapsed (registration/insurance/emissions) per 100 vehicles/quarter | Unmeasured (manual tracking) | ≤5 | ≤1 |
| Mean time from renewal-due alert to renewal completion | N/A | ≤7 days | ≤3 days |
| % of scheduled preventative maintenance completed on time | Unmeasured | ≥70% | ≥90% |
| Unplanned breakdown rate (per 10,000 km) | Customer-reported baseline | −15% vs. baseline | −35% vs. baseline |
| Fuel-bill/mileage disputes flagged for fraud review, per 1,000 fuel entries | N/A (no verification today) | Instrumented (baseline established) | −40% vs. MVP baseline |
| Disposal-approval SLA breach rate | N/A | ≤10% | ≤2% |
| Driver mobile app weekly active usage (of assigned drivers) | N/A | ≥80% | ≥95% |
| Platform availability (web/API) | N/A | 99.5% | 99.9% |

---

## 4. Critical Assumptions, Gaps & Recommendations — Decisions Required

This section exists because the source document, while directionally solid, contains several **weak or missing assumptions that materially affect architecture and cost**. Each is stated as: *Issue → Risk if unaddressed → Recommendation (default used in this PRD) → Alternative*. Engineering should **not** proceed past design review until these are confirmed or overridden.

### 4.1 Multi-tenancy model — **not addressed in v1.0**

> **DECISION CONFIRMED (see Section 19):** this is a single-company deployment, not multi-tenant SaaS. The Platform Operator role and tenant-provisioning scope described below are NOT part of this build and are documented for reference only.

- **Issue:** The source document never states whether FleetMX is (a) a multi-tenant SaaS product sold to many fleet-operating customers, or (b) a single-enterprise internal system.
- **Risk:** This determines whether every table needs a `TenantID`, whether "SuperAdmin" means "the customer's org admin" or "FleetMX's own platform operator," and whether billing/subscription logic is in scope.
- **Recommendation (adopted in this PRD):** Build as **multi-tenant SaaS**. The product is named and framed as a platform ("FleetMX"), which strongly implies a sellable product rather than a bespoke internal tool, and multi-tenancy is dramatically cheaper to design in from day one than to retrofit.
- **Consequence adopted:** We split the source's single "SuperAdmin" role into two:
  - **SuperAdmin (Tenant-level):** the customer's own admin — user/role management, system configuration, audit visibility, **scoped to their tenant only**. This matches v1.0's described SuperAdmin responsibilities.
  - **Platform Operator (new, FleetMX-vendor-side, not customer-facing):** tenant provisioning, billing/subscription, cross-tenant platform health monitoring, incident response. Out of scope for MVP UI; required for the platform to be operable as SaaS at all. See Section 5 phasing.
- **Alternative if rejected:** If FleetMX is in fact a single-enterprise deployment, drop `TenantID` from the data model (Section 11), drop the Platform Operator role, and drop subscription/billing scope entirely — this simplifies the system materially and should be decided **before** schema work begins.

### 4.2 Manual self-reported mileage/fuel vs. telematics — **weak assumption in v1.0**

- **Issue:** v1.0 Section 3.4 describes trip/fuel capture entirely via **driver self-entry + odometer photo upload**. For a platform explicitly named "Fleet Management," this is the industry's *weakest* data-integrity pattern — self-reported odometer and fuel-bill data is well documented to be a primary vector for fuel-card fraud and inflated mileage claims, and photo upload alone does not prevent staged/reused photos.
- **Risk:** The "Total Cost of Ownership" (module 3.5) and "Fuel Efficiency Report" (Accounts pages) both depend on trip/fuel accuracy. Building the flagship cost-analytics module on unverified manual input undermines the platform's core value proposition (business value bullet: "cost control through fuel monitoring").
> **DECISION CONFIRMED (see Section 19):** manual entry + photo upload is the permanent approach for this build, not just an MVP placeholder. Keep the anomaly-flagging queue (FR-TF-05) as-is since it's cheap insurance against bad data, but Phase 3 telematics (FR-TF-06) is deprioritized indefinitely unless revisited.

- **Recommendation:**
  - **MVP:** Keep manual entry + photo upload (matches v1.0, keeps cost/timeline low), but add **lightweight verification signals** that are cheap to build now and pay off immediately: (1) mobile GPS coordinate capture at trip start/end (device GPS, not a telematics device) to sanity-check claimed distance against straight-line/route distance; (2) OCR-based fuel-bill amount extraction cross-checked against manually entered amount; (3) anomaly flags (e.g., odometer reading lower than last recorded, fuel volume exceeding tank capacity for vehicle type) routed to Accounts' Approval Queue rather than auto-accepted.
  - **Phase 2/3 (strongly recommended, not in v1.0):** Integrate GPS/OBD-II telematics devices for vehicles where the economics justify it (high-value or high-mileage vehicles first), which gives continuous, tamper-resistant location/mileage/fuel-level data and eliminates manual entry for those vehicles. Design the Trip and Fuel entities now (Section 11) so telematics can populate the same tables a manual entry would, avoiding a schema migration later.
- **Alternative if rejected:** If budget truly restricts the platform to manual-only, at minimum implement the anomaly-flagging queue in MVP — shipping zero fraud controls on a cost-tracking product is a credibility risk with finance stakeholders.

### 4.3 Cloud vendor inconsistency — **direct contradiction in v1.0**

> **DECISION CONFIRMED (see Section 19):** neither AWS nor Azure will be used for this build. Use **PlanetScale** (managed, MySQL-compatible, free tier) for the database and **Railway or Render** (free tier) for backend hosting. File/photo uploads (odometer photos, fuel bill photos) will be stored via **Cloudinary's free tier** or **Supabase Storage** used purely as a file bucket (not its Postgres database) — pick whichever is simpler to integrate with the MySQL backend.

- **Issue:** Source Section 13.4 states "Storage: AWS Cloud Storage," Section 13.3 states cold/archival storage as "AWS Glacier/Azure Archive" (two vendors, unresolved "or"), and Section 13.5 requires SSO via "Azure AD/Okta." This is not a deliberate multi-cloud design — it reads as unreconciled draft notes.
- **Risk:** Running production workloads split across AWS and Azure without a stated reason multiplies networking, IAM, cost-management, and on-call complexity for no benefit at this stage.
- **Recommendation:** Standardize on **a single primary cloud (AWS, since it's already named for both primary storage and one archival option)** for compute, storage (S3), and archival (S3 Glacier / Glacier Deep Archive), retaining MySQL/Postgres, MongoDB, and OpenSearch as managed services (RDS/Aurora, Atlas or DocumentDB, Amazon OpenSearch Service) on that same cloud. Keep **Azure AD and Okta only as external Identity Providers federated into Keycloak** (Keycloak brokering external IdPs is a standard pattern and does not require running workloads on Azure) — this preserves v1.0's SSO requirement without adopting a second cloud.
- **Alternative if rejected:** If there is an actual business reason for Azure (e.g., an enterprise customer mandates Azure-only data residency), state it explicitly and scope it as a **tenant-level deployment option**, not a default architecture — do not silently run split-cloud infrastructure for all tenants.

### 4.4 Missing entities referenced in v1.0's own prose but absent from its data-entity table

- **Issue:** v1.0 Section 12 explicitly lists "Data Entities Managed: User, **Role**, Vehicle, Maintenance, Compliance, Cost, **AuditLog**, **Settings**, **Workflow**, **Policy**" — but Section 11's actual database entity table only defines Vehicle, Driver, Trip, Maintenance, Compliance, Fuel, Cost, and User. Role, AuditLog, Settings, Workflow, and Policy are never modeled.
- **Risk:** Without these, RBAC cannot be granular (v1.0's own "Configure role-based access control" bullet is unimplementable with only a `Role` string field on `User`), the "immutable audit logs" requirement (stated three times in v1.0) has no table to write to, and the approval/escalation behavior described in Section 5 of v1.0 ("SLA expiry moves requests to RED violation status") has no entity to hold that state.
- **Recommendation:** Section 11 of this PRD adds `Role`, `Permission`, `RolePermission`, `AuditLog`, `Settings`, `ApprovalRequest` (the "Workflow" concept, modeled concretely), `Policy`, `Document`, `Notification`, and `Tenant` — all directly required to deliver features v1.0 already promised in prose.
- **Alternative:** None recommended — these are not optional additions, they are required to build what v1.0 already committed to.

### 4.5 No offline-conflict-resolution strategy for the Driver mobile app

- **Issue:** v1.0 names React Native specifically for "offline sync" but never defines what happens when a driver logs a trip offline and the assigned vehicle/route data has changed server-side by the time they reconnect.
- **Recommendation:** MVP conflict policy — **client writes are queued locally and applied server-side as new records (never overwritten)**; if a referenced entity (e.g., assigned vehicle) changed server-side in the interim, the sync flags the record for Admin review rather than silently applying it. See Section 9.7.

### 4.6 Data residency / privacy regulation not addressed

> **DECISION CONFIRMED (see Section 19):** India is the only target market. DPDP Act 2023 is the sole privacy compliance target — GDPR extensibility is out of scope and should not be over-engineered for.

- **Issue:** v1.0's use of RTO (India's Regional Transport Office) terminology and INR currency strongly implies an India-primary market, but no privacy regulation is named despite storing driver PII, license numbers, and (with Phase 3 telematics) location trails.
- **Recommendation:** Treat **India's Digital Personal Data Protection Act, 2023 (DPDP Act)** as the baseline compliance target for MVP (consent capture for driver data, data-principal rights, breach notification, data localization awareness), and design privacy controls to be extensible to GDPR for any EU-based tenant. **Decision Required:** confirm target markets before Section 15's compliance requirements are finalized.

### 4.7 EV fleets not addressed

- **Issue:** v1.0's fuel model assumes liquid/gas fuel only; "FuelType" is listed as a vehicle field but nothing in Trip/Fuel/Cost modules accounts for EV charging cost or battery health, despite this being increasingly standard for fleet platforms.
- **Recommendation:** Add EV as a first-class `FuelType` enum value now, and add a `ChargingSession` entity in Phase 3 rather than retrofitting fuel-cost logic later. See Section 11.2 and Section 17.

---

## 5. Scope & Release Phasing

### 5.1 In Scope (all phases)

Vehicle acquisition & lifecycle tracking, preventative maintenance scheduling, compliance & licensing tracking, trip/fuel/distance tracking, total cost of ownership & disposal workflow, role-based dashboards, notifications, audit logging, document management, multi-tenant SaaS operation.

### 5.2 Out of Scope (explicitly, to prevent scope creep)

- Route planning / turn-by-turn navigation for drivers (only *record* trips, do not *plan* them, in MVP/Phase 2).
- Payroll or driver salary processing (Accounts module handles vehicle-related costs only, not HR/payroll).
- Insurance claims processing workflow (tracking policy expiry/renewal only; claims handled outside FleetMX).
- Public consumer-facing features; FleetMX is strictly B2B/internal-fleet tooling.
- Autonomous/self-driving vehicle telemetry.

### 5.3 Phased Roadmap

| Phase | Timeframe (indicative) | Scope |
|---|---|---|
| **MVP (Phase 1)** | ~16–20 weeks | Vehicle acquisition, Compliance & Licensing, Maintenance scheduling/reminders, manual Trip/Fuel entry with photo + basic anomaly flags, Cost dashboard (basic TCO, no disposal automation), User/Role management, core RBAC, Email notifications, Audit logging (core actions), Web app for Admin/Accounts/Manager/SuperAdmin, Mobile app (Driver) with offline queueing |
| **Phase 2** | +10–14 weeks | Approval/Workflow engine (Temporal) with SLA + escalation for disposal & expense approvals, Disposal workflow end-to-end, Advanced Analytics & Reports, SMS/Push notifications, Document OCR/IDP for compliance docs, RTO/VAHAN-style registration validation integration (region-dependent), Azure AD/Okta SSO federation via Keycloak |
| **Phase 3** | +12–16 weeks | GPS/OBD-II telematics integration (deprioritized indefinitely — see Section 4.2), Predictive maintenance (ML on maintenance/breakdown history), EV fleet support (charging sessions, battery health), Fuel-card provider integrations, ML-based fraud/anomaly detection on fuel & mileage, Public API for third-party integrations |

---

## 6. Personas

| Persona | Role | Context & Goals | Constraints |
|---|---|---|---|
| **Rajesh, 32** | Driver | Drives a delivery van 6 days/week; wants trip/fuel logging to take <60 seconds; often on highways with poor connectivity | Basic Android phone, moderate tech literacy, needs offline capture with large touch targets |
| **Priya, 28** | Admin | Onboards new vehicles, uploads RC/insurance docs, manages 200+ vehicle compliance calendar | Needs bulk import (CSV) for vehicle onboarding, dreads manually tracking 200+ renewal dates |
| **Anil, 41** | Accounts | Reconciles fuel/maintenance bills, produces monthly TCO and statutory cost reports | Needs exportable Excel/PDF reports; auditors require traceability to source bill photo |
| **Sunita, 45** | Manager | Oversees regional fleet utilization, approves disposal requests, reviews compliance status weekly | Frequently mobile/on-the-go; needs a responsive approval flow, not just desktop-only |
| **Vikram, 38** | SuperAdmin (tenant) | IT lead for the fleet-owning company; configures roles, thresholds, SSO, reviews audit logs | Security-conscious; needs MFA, granular RBAC, and confidence that logs are tamper-evident |

---

## 7. Roles & Permission Matrix

Roles carried over unchanged from v1.0 in name and intent; **Role/Permission are now modeled as first-class entities** (Section 11) rather than a fixed enum, so custom roles can be added in Phase 2 without a schema change. The matrix below is the **default system role template** shipped at MVP.

| Module / Action | Driver | Admin | Accounts | Manager | SuperAdmin |
|---|---|---|---|---|---|
| Vehicle: Create/Edit | – | C/U | R | R | R |
| Vehicle: View | Own assigned | All | All | All | All |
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

*(C = Create, R = Read, U = Update, D = Delete; blank = no access)*

---

## 8. Functional Requirements

Requirement IDs follow `FR-<Module>-<Seq>`. Priorities use MoSCoW **for MVP** unless a phase is explicitly noted.

### 8.1 Vehicle Acquisition & Lifecycle (`FR-VA`)

**FR-VA-01 — Register a new vehicle** `MUST`
> As an **Admin**, I want to enter a new vehicle's registration, VIN, type, model, year, fuel type, purchase date, and cost, and upload supporting documents, so that the vehicle is tracked from day one.

- **Given** I am logged in as Admin and on the Vehicle Acquisition page
- **When** I submit the form with a registration number, VIN, model, year, fuel type, purchase date, and purchase cost, and at least one document
- **Then** a new Vehicle record is created with status `InAcquisition`, a corresponding `Cost` record is initialized with `PurchaseCost`, and an `AuditLog` entry is written
- **And** the retirement date is auto-calculated per the tenant's configured default vehicle-life policy (Settings) unless explicitly overridden

**FR-VA-02 — Prevent duplicate registration numbers** `MUST`
> As an **Admin**, I want the system to reject a vehicle registration number that already exists in my tenant, so that I don't create duplicate/conflicting records.

- **Given** a Vehicle with registration `MH12AB1234` already exists in my tenant
- **When** I attempt to create another vehicle with the same registration number
- **Then** the system rejects the submission with a clear duplicate-record error and does not create a new record

**FR-VA-03 — Search and filter vehicles** `MUST`
> As an **Admin/Manager**, I want to search vehicles by VIN, registration, type, or fuel type, so that I can quickly locate a specific vehicle or vehicle segment.

**FR-VA-04 — Bulk vehicle import via CSV** `SHOULD` (raise to MUST if pilot customer has >50 existing vehicles at onboarding)
> As an **Admin**, I want to bulk-import vehicles via CSV, so that onboarding an existing fleet doesn't require 200+ manual entries.

**FR-VA-05 — Acquisition/lifecycle reporting** `SHOULD`
> As an **Admin/Manager**, I want reports on acquisition trends, costs, and vehicle lifecycle stage distribution, so that I can plan future purchases.

---

### 8.2 Preventative Maintenance (`FR-PM`)

**FR-PM-01 — Schedule maintenance by mileage or time interval** `MUST`
> As an **Admin**, I want to define a maintenance schedule per vehicle (e.g., every 10,000 km or every 6 months, whichever first), so that services happen proactively.

- **Given** a vehicle with a defined maintenance interval of 10,000 km
- **When** the vehicle's recorded odometer reading (from Trip logs) crosses a multiple of 10,000 km, or the time-based interval elapses, whichever occurs first
- **Then** a `Maintenance` record is auto-created with status `Scheduled` and a notification is sent to the Admin and assigned Driver

**FR-PM-02 — Service reminders** `MUST`
> As a **Driver/Admin**, I want to receive a reminder before a scheduled service is due, so that maintenance isn't missed.

- **Given** a scheduled Maintenance record with `DateScheduled` within the tenant's configured reminder window (default 7 days)
- **When** the reminder window is entered
- **Then** the system sends an email notification (Phase 2: also SMS/push) to the Admin and assigned Driver, and creates an in-app alert visible on both dashboards

**FR-PM-03 — Record maintenance completion & cost** `MUST`
> As an **Admin**, I want to mark a maintenance task complete with actual cost and service provider, so that the Cost/TCO ledger stays accurate.

- **Given** a Maintenance record with status `Scheduled`
- **When** Admin marks it `Completed` with a cost and completion date
- **Then** `Vehicle.Status` returns to `Active` (from `UnderMaintenance` if it was set), the `Cost.MaintenanceCostYTD` is incremented, and next-due mileage/date is recalculated

**FR-PM-04 — Maintenance history per vehicle** `MUST`
> As an **Admin/Manager**, I want to view the full maintenance history of a vehicle, so that I can assess reliability before disposal decisions.

---

### 8.3 Compliance & Licensing (`FR-CL`)

**FR-CL-01 — Track registration, insurance, and emissions expiry** `MUST`
> As an **Admin**, I want each vehicle's registration renewal date, insurance expiry, and emissions test due date tracked in one place, so that nothing lapses unnoticed.

**FR-CL-02 — Proactive renewal alerts** `MUST`
> As an **Admin**, I want automated alerts at 30/15/7/1 days before any compliance item expires, so that I have time to act.

- **Given** a Compliance record with `InsuranceExpiry` 30 days away
- **When** the daily compliance-check job runs
- **Then** a Notification is created and sent per the tenant's configured channel(s), and the item appears in the Admin dashboard's "Compliance Alerts" widget
- **And** if the item passes its expiry date without renewal, `Compliance.Status` is set to `Expired` and escalated to Manager per FR-WF rules

**FR-CL-03 — Driver license compliance status** `MUST`
> As a **Driver**, I want to see my own license expiry status, so that I know when I need to renew.

**FR-CL-04 — Compliance document repository** `MUST`
> As an **Admin**, I want to upload and version insurance policy documents/RC copies against a vehicle, so that they're available for audit without hunting through email.

---

### 8.4 Trip, Fuel & Distance Tracking (`FR-TF`)

**FR-TF-01 — Log a trip (manual, MVP)** `MUST`
> As a **Driver**, I want to log a trip with start/end location, odometer reading, and an odometer photo, so that mileage is recorded even without a telematics device.

- **Given** I am a Driver assigned to Vehicle `MH12AB1234`
- **When** I start a trip, the app captures my device GPS coordinates as `StartLocation`, and on ending the trip captures `EndLocation` and prompts for odometer photo + reading
- **Then** a `Trip` record is created with status `Submitted`, distance is computed from odometer delta, and GPS coordinates are stored for anomaly cross-checking (FR-TF-05)
- **And** if I am offline, the trip is queued locally and synced per the conflict policy in Section 9.7

**FR-TF-02 — Log fuel purchase** `MUST`
> As a **Driver**, I want to record fuel quantity/cost and upload the bill photo, so that fuel spend is captured against the correct vehicle.

**FR-TF-03 — Approve/reject fuel & trip entries** `MUST`
> As **Accounts**, I want to review flagged fuel/trip entries in an Approval Queue, so that anomalies are caught before they hit the cost ledger.

- **Given** a Fuel entry where the OCR-extracted bill amount differs from the manually entered amount by more than a configurable threshold (default 5%)
- **When** the entry is submitted
- **Then** it is routed to the Approval Queue with status `PendingApproval` instead of being auto-accepted into `Cost`
- **And** Accounts can Approve (posts to Cost) or Reject (returns to Driver with a reason) with mandatory remarks on rejection

**FR-TF-04 — Fuel efficiency / consumption reports** `MUST`
> As **Accounts/Manager**, I want reports comparing mileage vs. fuel consumption per vehicle, so that I can spot inefficient vehicles or drivers.

**FR-TF-05 — Anomaly flagging on trip/fuel data** `MUST` *(net-new — see Section 4.2)*
> As the **system**, I want to flag trips where claimed distance deviates significantly from GPS-derived straight-line distance (adjusted for road-distance factor), or fuel entries exceeding the vehicle's tank capacity, so that fraud/error is caught before cost data is trusted.

**FR-TF-06 — Telematics-sourced trip/fuel data** `MUST (Phase 3)` `WON'T-now (MVP)`
> As the **system**, I want to accept trip/fuel/location data from an integrated GPS/OBD-II device for instrumented vehicles, populating the same `Trip`/`Fuel` tables as manual entry, so that instrumented vehicles require no driver data entry.

---

### 8.5 Total Cost of Ownership & Disposal (`FR-TCO`)

**FR-TCO-01 — Consolidated cost dashboard per vehicle** `MUST`
> As **Accounts/Manager**, I want a single view of purchase, maintenance, insurance, and fuel cost per vehicle (and fleet-wide rollups), so that I understand true ownership cost.

**FR-TCO-02 — Disposal threshold alerting** `MUST`
> As the **system**, I want to alert Admin/Manager when a vehicle's cumulative maintenance+fuel cost as a % of purchase cost exceeds a tenant-configured threshold, so that aging vehicles are flagged for disposal review before they become money pits.

**FR-TCO-03 — Disposal request & approval workflow** `MUST (Phase 2 for full SLA/escalation; basic single-step approval MUST at MVP)`
> As an **Admin**, I want to request disposal of a vehicle with a reason, and have it routed to Manager for approval, so that disposal isn't unilateral.

- **Given** Admin submits a Disposal request for a vehicle
- **When** the request is created
- **Then** an `ApprovalRequest` is created (`Type=DisposalApproval`, `Status=Pending`) with an SLA deadline per Settings, visible in Manager's Approval queue
- **When** Manager approves
- **Then** `Vehicle.Status → DisposalApproved`, and on final resale/scrap confirmation, `Vehicle.Status → Disposed`, `Cost.DisposalValue` recorded, and TCO is finalized (read-only) for that vehicle
- **When** the SLA deadline passes with no Manager action *(Phase 2)*
- **Then** `ApprovalRequest.Status → SLA_Breached` and escalates to SuperAdmin per FR-WF-02

---

### 8.6 Approval / Workflow Engine (`FR-WF`) — *(Phase 2 for full engine; MVP ships single-step approvals hardcoded per module)*

**FR-WF-01 — Maker-checker-reviewer approval chains** `MUST (Phase 2)`
> As a **SuperAdmin**, I want to configure approval chains (who approves what, at what cost/severity threshold) per tenant, so that governance matches our org structure.

**FR-WF-02 — SLA breach escalation** `MUST (Phase 2)`
> As the **system**, I want any approval request whose SLA deadline passes without action to automatically move to a `RED` violation state and escalate to the next role up, so that nothing silently stalls. *(Matches v1.0 Section 12 "No auto-approval allowed — SLA expiry moves requests to RED violation status.")*

**FR-WF-03 — Mandatory remarks on approval/rejection** `MUST`
> As the **system**, I want to require a remark from any approver on every decision, so that accountability is preserved. *(Matches v1.0's stated enforcement rule.)*

---

### 8.7 Notifications & Alerts (`FR-NT`)

**FR-NT-01 — Multi-channel notification delivery** `MUST (email at MVP); SHOULD (SMS/push, Phase 2)`
> As any **role**, I want to receive alerts (compliance expiry, maintenance due, approval requests, SLA breaches) via email at minimum, so that I don't have to poll the dashboard.

**FR-NT-02 — In-app notification center** `MUST`
> As any **role**, I want a persistent, readable list of my alerts inside the app, so that I have a record even if I missed the email.

---

### 8.8 User, Role & Tenant Management (`FR-UM`)

**FR-UM-01 — Create/manage users and assign roles** `MUST`
> As a **SuperAdmin**, I want to create users, assign them to a role, and deactivate them on offboarding, so that access stays current.

**FR-UM-02 — Custom roles & granular permissions** `SHOULD (MVP ships fixed 5 roles); MUST (Phase 2 custom roles)`
> As a **SuperAdmin**, I want to define custom roles with a specific permission set beyond the 5 defaults, so that our org's actual structure is reflected.

**FR-UM-03 — Tenant provisioning** `MUST (Platform Operator, Phase 2)`
> As a **Platform Operator**, I want to provision a new tenant (org) with an initial SuperAdmin, so that a new customer can onboard.

---

### 8.9 Audit Logging (`FR-AU`)

**FR-AU-01 — Immutable audit log of state-changing actions** `MUST`
> As a **SuperAdmin**, I want every create/update/delete/approve action logged with actor, timestamp, before/after state, and IP address, and that log to be append-only, so that we have audit readiness.

- **Given** any state-changing action (e.g., Disposal approval, Compliance update, User role change)
- **When** the action completes successfully
- **Then** an `AuditLog` record is written in the same transaction (or via guaranteed-delivery event) capturing actor, action, entity type/ID, before/after state, and timestamp
- **And** no API or UI path exists to update or delete an existing `AuditLog` record

---

### 8.10 Dashboards & Analytics (`FR-DB`)

Per-role dashboards as defined in v1.0 Section 8, retained: Driver (trips/fuel/compliance-pending), Admin (acquisition pipeline/maintenance schedule/compliance alerts), Accounts (cost breakdown/spend trends/fuel efficiency), Manager (utilization/downtime/compliance status), SuperAdmin (system health/user activity/audit logs). **`MUST` for MVP** except advanced predictive/ML widgets which are `Phase 3`.

### 8.11 Document Management (`FR-DM`)

**FR-DM-01 — Upload/version documents against any entity** `MUST`
**FR-DM-02 — OCR-based data extraction from uploaded bills/documents** `SHOULD (Phase 2)`

---

## 9. Non-Functional Requirements

### 9.1 Performance
- API p95 latency: ≤300ms for read endpoints, ≤800ms for write endpoints including file upload handoff (actual file upload streamed directly to object storage via pre-signed URL, not proxied through the API for latency/cost reasons).
- Dashboard initial load: ≤2s on a 4G connection.

### 9.2 Scalability
- MVP target: support 50,000 vehicles and 100,000 users per deployment, horizontally scalable via Kubernetes HPA on CPU/queue-depth.
- Data partitioning strategy for `Trip`/`Fuel` tables (highest write volume) by time range, per v1.0's stated MySQL partitioning intent.

### 9.3 Availability & Disaster Recovery
- Target 99.5% (MVP) → 99.9% (GA) uptime for web/API, excluding published maintenance windows.
- RPO ≤ 15 minutes, RTO ≤ 4 hours for the primary transactional database.
- Automated daily backups, retained 35 days rolling + monthly archival per Section 9.5 retention policy.

### 9.4 Security
- OWASP ASVS Level 2 baseline; quarterly third-party penetration testing before each major GA.
- TLS 1.3 in transit, AES-256 at rest (matches v1.0).
- MFA **mandatory** for SuperAdmin and Admin roles; recommended (not mandatory) for Accounts/Manager; not required for Driver (mobile, high-frequency low-privilege use — MFA fatigue risk outweighs benefit at that privilege level).
- Password hashing via bcrypt or argon2id (v1.0 names a `PasswordHash` field but not an algorithm — this closes that gap).

### 9.5 Data Retention & Privacy
- Audit logs: retained minimum 7 years (financial/compliance record standard).
- Trip/Fuel operational data: retained 5 years, then exported to cold backup (e.g., PlanetScale backup export), not deleted, given TCO/audit relevance.
- Driver PII: retention and deletion governed by DPDP Act 2023 data-principal rights (see Section 4.6, Section 15) — **Open (Q7):** exact retention period pending legal review.

### 9.6 Accessibility & Localization
- Web app: WCAG 2.1 AA conformance.
- MVP languages: English + Hindi (given RTO/INR framing); currency: **INR only, hardcoded** (India-only deployment — see Section 4.6 and Section 19 Q4).

### 9.7 Offline Support & Sync (Driver mobile app)
- Local-first write queue (e.g., WatermelonDB/SQLite) for Trip/Fuel entries created offline.
- **Conflict policy:** offline-created records are never silently overwritten server-side; if a referenced entity (e.g., vehicle assignment) changed in the interim, the synced record is flagged `NeedsReview` and routed to Admin rather than auto-applied.

### 9.8 Observability
- Structured logging + distributed tracing across microservices (net-new — not in v1.0); minimum: request tracing correlated by `UserID` + `RequestID`, dashboards for API error rate/latency, alerting on SLA-relevant thresholds (compliance-check job failures, notification delivery failures).

### 9.9 Device & Browser Support
- Web: latest 2 versions of Chrome, Edge, Firefox, Safari.
- Mobile: iOS 15+, Android 10+.

---

## 10. System Architecture

> **Note for AI coding agents and engineers:** §10.1–§10.3 describe the **Phase 2/3 target architecture** (microservices, Kong, Kafka, Redis, Temporal, Docker/Kubernetes). **§10.4 is what is actually being built right now.** Do not implement any component listed in §10.1–§10.3 that is not also present in §10.4.

### 10.1 High-Level Architecture — *Phase 2/3 Target (not the current build — see §10.4)*

```mermaid
graph TB
    subgraph Clients
        MobileApp["Driver Mobile App (React Native)"]
        WebApp["Admin/Accounts/Manager/SuperAdmin Web App (Next.js)"]
    end
    subgraph Edge
        Gateway["Kong API Gateway (authN/z, rate limiting, routing)"]
    end
    subgraph Services["Backend Microservices (FastAPI, Docker + Kubernetes)"]
        VehicleSvc["Vehicle Service"]
        TripSvc["Trip & Fuel Service"]
        MaintSvc["Maintenance Service"]
        ComplianceSvc["Compliance Service"]
        CostSvc["Cost & TCO Service"]
        UserSvc["User / Role / Tenant Service"]
        WorkflowSvc["Workflow Engine (Temporal)"]
        NotifSvc["Notification Service"]
        AuditSvc["Audit Service"]
        DocSvc["Document / IDP Service"]
    end
    subgraph Data["Data Layer"]
        MySQL[("MySQL (PlanetScale) - transactional")]
        Mongo[("MongoDB - document metadata")]
        Redis[("Redis - cache/session")]
        Kafka[["Kafka - event bus"]]
        FileStore[("Cloudinary / Supabase Storage - file uploads")]
        OS[("OpenSearch - search")]
    end
    MobileApp --> Gateway
    WebApp --> Gateway
    Gateway --> VehicleSvc
    Gateway --> TripSvc
    Gateway --> MaintSvc
    Gateway --> ComplianceSvc
    Gateway --> CostSvc
    Gateway --> UserSvc
    Gateway --> WorkflowSvc
    Gateway --> DocSvc
    VehicleSvc --> MySQL
    TripSvc --> MySQL
    TripSvc --> FileStore
    MaintSvc --> MySQL
    ComplianceSvc --> MySQL
    CostSvc --> MySQL
    UserSvc --> MySQL
    UserSvc --> Redis
    DocSvc --> Mongo
    DocSvc --> FileStore
    VehicleSvc --> Kafka
    TripSvc --> Kafka
    MaintSvc --> Kafka
    ComplianceSvc --> Kafka
    WorkflowSvc --> Kafka
    Kafka --> NotifSvc
    Kafka --> AuditSvc
    AuditSvc --> MySQL
    NotifSvc --> Redis
    MySQL --> OS
```

### 10.2 Service Boundaries (rationale) — *Phase 2/3 Target (not the current build — see §10.4)*

> **This section describes the eventual microservices decomposition and is retained for Phase 2/3 reference only. The MVP build (§10.4) is a single FastAPI monolith — module folders inside the monolith map 1:1 to the service boundaries below so the split can happen later without schema migration.**

Each module in Section 8 maps to a bounded-context microservice to allow independent scaling (Trip/Fuel is by far the highest write-volume service given per-trip driver entries) and independent deployment cadence. `AuditSvc` and `NotifSvc` subscribe to the Kafka event bus rather than being called synchronously, so that a notification-provider outage cannot block a vehicle update, and so audit-log writes cannot be bypassed by a service forgetting to call an SDK (**net-new — closes a gap in v1.0**, which names "immutable audit logs" as a requirement but no architecture to guarantee it).

### 10.3 Revised Technology Stack (vs. v1.0, with rationale)

| Layer | v1.0 stated | This PRD's recommendation | Rationale for change |
|---|---|---|---|
| Web frontend | "React (SSR)" | **Next.js (React, TypeScript)** | Plain React has no built-in SSR; Next.js is the standard way to get it. TypeScript added — undefined in v1.0, but essential for a multi-role, multi-entity enterprise app to catch integration errors at compile time. |
| Mobile | React Native | **React Native (TypeScript)**, WatermelonDB for offline queue | Kept as-is; WatermelonDB added to satisfy the offline-sync requirement v1.0 names but doesn't design for. |
| Backend | FastAPI (Python) | **Kept: FastAPI (Python)** | No change — appropriate choice for this domain. |
| Workflow engine | Temporal | **Kept: Temporal** | Correct choice for maker-checker-reviewer + SLA escalation. |
| Microservices | Docker + Kubernetes | **Kept** | No change. |
| API Gateway | Kong | **Kept** | No change. |
| Event bus | *not specified* | **Added: Kafka (or RabbitMQ if lower ops overhead preferred)** | Required to decouple Audit/Notification services from core write paths (Section 10.2) — a real gap in v1.0, which has microservices but no stated way for them to communicate asynchronously. |
| Transactional DB | MySQL | **DECISION CONFIRMED (see Section 19): MySQL selected over PostgreSQL.** Hosted on PlanetScale (managed, MySQL-compatible, free tier). Trade-off accepted: MySQL has weaker native geospatial support than PostGIS — trip start/end coordinates will be stored as plain `DECIMAL` latitude/longitude columns instead of a native geography type, with distance-anomaly checks (FR-TF-05) computed in application code using the Haversine formula rather than a database spatial query. | Decision Required resolved — see §19 Q5. |
| Document metadata | MongoDB | **Kept** | No change. |
| Archival | "AWS Glacier/Azure Archive" | **Cloudinary (free tier) or Supabase Storage (file bucket only, not its Postgres DB)** — whichever is simpler to integrate with the MySQL backend | AWS/Azure not used — see Section 4.3 decision. |
| Search | OpenSearch | **Kept (Amazon OpenSearch Service, managed)** | No change, managed for ops simplicity. |
| Document storage | AWS Cloud Storage | **Cloudinary (free tier) or Supabase Storage (file bucket only)** for odometer photos, fuel bill photos, and compliance documents | AWS not used — see Section 4.3 decision. |
| Document processing | OCR/NLP/ML | **Kept**, scoped to Phase 2 | Matches v1.0 intent; scoped into roadmap since it's non-trivial. |
| Auth | JWT + OAuth2 + SSO (Azure AD/Okta) | **Kept, via Keycloak as IdP broker** | Keycloak issues the JWTs and federates to Azure AD/Okta as external IdPs — avoids running Azure infrastructure just for SSO (Section 4.3). |
| RBAC/ABAC | Keycloak | **Kept**, backed by `Role`/`Permission` tables (Section 11) | v1.0 names Keycloak for RBAC/ABAC but has no `Role` entity to back it — closed in this PRD. |
| Cache/session | *not specified* | **Added: Redis** | Required for session storage and hot-path caching (compliance-alert lookups, dashboard aggregates). |
| Backend hosting | *not specified* | **Railway or Render (free tier)** | AWS/Azure not used — see Section 4.3 decision. |

### 10.4 Simplified MVP Build Architecture — *This is what is actually being built*

> **DECISION CONFIRMED (see Section 19):** The components listed below are the complete and authoritative stack for the current build phase. Nothing in §10.1–§10.3 that is absent from this section should be implemented, scaffolded, or assumed.

#### Stack decisions

| Layer | Decision | Notes |
|---|---|---|
| Backend framework | **FastAPI (Python), single monolith** | One `uvicorn`-served app. Internally organised into module folders (`vehicle/`, `trip/`, `fuel/`, `maintenance/`, `compliance/`, `cost/`, `disposal/`, `user/`, `auth/`) so the codebase is split-ready for Phase 2 without restructuring. |
| Database | **MySQL via PlanetScale** | Connection string in environment variable `DATABASE_URL`. SQLAlchemy (async) as the ORM. Alembic for schema migrations. |
| File / photo storage | **Cloudinary (free tier)** | Used for odometer photos and fuel bill photos. Upload via Cloudinary's signed-upload API; store the returned `public_id` / `secure_url` in the DB. |
| Auth | **Plain JWT (email + password)** | `python-jose` or `PyJWT` for token signing/verification. No Keycloak, no OAuth2 SSO, no external IdP. Access token (short-lived) + refresh token (long-lived, stored in DB). Role is encoded as a claim in the JWT. |
| RBAC enforcement | **FastAPI dependency injection** | A `require_role(*roles)` dependency on each router checks the JWT claim. No external policy engine. |
| Backend hosting | **Railway or Render (free tier)** | Single `uvicorn` process. Environment variables set via platform dashboard. |
| Frontend (web) | **React (Vite + JavaScript)** — built after backend | Admin / Accounts / Manager / SuperAdmin web app. Built after all backend endpoints are complete and tested. |
| Frontend (mobile) | **React Native** — built after backend | Driver mobile app. Built after backend is complete. |
| Email notifications | **SMTP via SendGrid or Resend free tier** | Used for compliance alerts and maintenance reminders. Direct SMTP call from the FastAPI app — no message queue. |
| Audit logging | **Direct DB write (same MySQL)** | `AuditLog` table written in the same request context (no Kafka). Append-only enforced at application layer (no DELETE/UPDATE routes) and by DB grant policy on PlanetScale. |

#### Explicitly excluded from this build phase

| Component | Reason excluded | When it becomes relevant |
|---|---|---|
| Kong API Gateway | Unnecessary for a monolith; auth/rate-limiting handled in FastAPI middleware | Phase 2 if splitting to microservices |
| Kafka / RabbitMQ | No async service-to-service messaging needed in a monolith | Phase 2 with microservices |
| Redis | Session handled via JWT; no hot-path cache needed at MVP scale | Phase 2 if dashboard queries become slow |
| Temporal workflow engine | MVP uses single-step hardcoded approvals (FR-WF at MVP) | Phase 2 for SLA escalation chains |
| Docker / Kubernetes | Railway/Render handle containerisation transparently | Phase 2/3 if self-hosting or enterprise deployment |
| MongoDB | Document metadata stored as JSON columns in MySQL at MVP | Phase 2 if document-search volume justifies it |
| OpenSearch | No full-text search requirement at MVP; MySQL `LIKE` queries sufficient | Phase 2/3 |
| Keycloak / SSO / OAuth2 | Plain JWT is sufficient for single-company internal deployment | Phase 2 if enterprise SSO (Azure AD / Okta) is required |

---

## 11. Data Model

### 11.1 Entity-Relationship Overview

```mermaid
erDiagram
    USER ||--o| DRIVER : "specializes as"
    USER }o--|| ROLE : "assigned"
    ROLE ||--o{ ROLE_PERMISSION : grants
    PERMISSION ||--o{ ROLE_PERMISSION : "granted via"
    VEHICLE ||--o{ TRIP : "used in"
    VEHICLE ||--o{ MAINTENANCE : "scheduled for"
    VEHICLE ||--o| COMPLIANCE : "tracked by"
    VEHICLE ||--o| COST : "aggregated in"
    VEHICLE ||--o{ FUEL : "fueled via"
    VEHICLE ||--o| DISPOSAL : "disposed via"
    DRIVER ||--o{ TRIP : logs
    DRIVER ||--o{ FUEL : submits
    TRIP ||--o| FUEL : "may consume"
    VEHICLE ||--o{ DOCUMENT : "has attached"
    USER ||--o{ AUDIT_LOG : performs
    USER ||--o{ NOTIFICATION : receives
    DISPOSAL ||--o| APPROVAL_REQUEST : triggers
    FUEL ||--o| APPROVAL_REQUEST : "may trigger"
    SETTINGS ||--o{ VEHICLE : "configures defaults for"
    POLICY ||--o{ VEHICLE : "governs"
```

### 11.2 Entity Definitions

> Entities marked **(new)** do not exist in v1.0's Section 11 table but are required by requirements v1.0 itself describes elsewhere (Section 4.4).
>
> **Single-tenant note (see Section 4.1, Section 19 Q1):** `TenantID` columns have been removed from all entity tables below. The standalone `Tenant` entity is omitted entirely. `Role` scoping is system-wide, not per-tenant.

**User**
| Field | Type | Notes |
|---|---|---|
| UserID | UUID PK | |
| RoleID | UUID FK → Role | replaces v1.0's free-text `Role` field |
| Name, Email, Phone | string | |
| PasswordHash | string | bcrypt/argon2id (algorithm specified — gap closed, Section 9.4) |
| MFAEnabled | boolean | |
| Status | enum(Active/Deactivated) | |
| LastLoginAt, CreatedAt | timestamp | |

**Role (new)** / **Permission (new)** / **RolePermission (new)**
| Entity | Key Fields |
|---|---|
| Role | RoleID, Name, IsSystemRole |
| Permission | PermissionID, Resource, Action (C/R/U/D/Approve), Description |
| RolePermission | RoleID FK, PermissionID FK (mapping table) |

**Driver** — specialization of User (`RoleID = Driver`)
| Field | Type | Notes |
|---|---|---|
| DriverID | UUID PK, = UserID | |
| LicenseNo, LicenseClass | string | |
| LicenseExpiry | date | |
| AssignedVehicleID | UUID FK, nullable | |

**Vehicle**
| Field | Type | Notes |
|---|---|---|
| VehicleID | UUID PK | |
| RegistrationNo | string, unique | |
| VIN | string | |
| Type | enum | 2W/4W/LCV/HCV/etc. |
| Model, Make, Year | string/int | |
| FuelType | enum | Petrol/Diesel/CNG/Electric/Hybrid — **Electric added (Section 4.7)** |
| PurchaseDate, PurchaseCost | date/decimal | |
| RetirementDate | date, nullable, auto-computed | |
| Status | enum | InAcquisition/Active/UnderMaintenance/DisposalRequested/DisposalApproved/Disposed |
| Color | string | |
| OdometerReadingCurrent | int | derived from latest Trip |
| AssignedDriverID | UUID FK, nullable | |
| CreatedAt, UpdatedAt | timestamp | |

**Trip**
| Field | Type | Notes |
|---|---|---|
| TripID | UUID PK | |
| VehicleID, DriverID | UUID FK | |
| StartLat, StartLng | DECIMAL(9,6) | pair of columns, not a spatial type — see Section 10.3; device GPS captured by mobile app |
| EndLat, EndLng | DECIMAL(9,6) | pair of columns, not a spatial type — see Section 10.3 |
| StartOdometer, EndOdometer | int | |
| Distance | int, computed | |
| StartTime, EndTime | timestamp | |
| OdometerPhotoURL | string | Cloudinary/Supabase Storage reference |
| Status | enum | Draft/Submitted/Approved/Disputed/NeedsReview |
| Source | enum | Manual — (Telematics deprioritized, see Section 4.2) |

**Fuel**
| Field | Type | Notes |
|---|---|---|
| FuelID | UUID PK | |
| VehicleID, DriverID | UUID FK | |
| TripID | UUID FK, nullable | |
| Quantity, UnitCost, TotalCost | decimal | |
| Date | date | |
| BillPhotoURL | string | |
| OCRExtractedAmount | decimal, nullable | Phase 2 |
| Status | enum | PendingApproval/Approved/Rejected |

**Maintenance**
| Field | Type | Notes |
|---|---|---|
| MaintenanceID | UUID PK | |
| VehicleID | UUID FK | |
| Type | enum(Inspection/Service/Repair) | |
| DateScheduled, DateCompleted | date | |
| Cost | decimal | |
| ServiceProvider | string | |
| NextDueMileage, NextDueDate | int/date | |
| Status | enum(Scheduled/Completed/Overdue) | |

**Compliance**
| Field | Type | Notes |
|---|---|---|
| ComplianceID | UUID PK | |
| VehicleID | UUID FK | |
| RegistrationExpiry, EmissionExpiry, InsuranceExpiry | date | |
| InsuranceProvider, PolicyNumber | string | |
| Status | enum(Compliant/Due/Expired) | |

**Cost**
| Field | Type | Notes |
|---|---|---|
| CostID | UUID PK | |
| VehicleID | UUID FK | |
| PurchaseCost, MaintenanceCostYTD, InsuranceCostYTD, FuelCostYTD, DisposalValue | decimal | |
| TCO | decimal, computed | sum of above minus disposal value |
| LastUpdated | timestamp | |

**Disposal**
| Field | Type | Notes |
|---|---|---|
| DisposalID | UUID PK | |
| VehicleID | UUID FK | |
| RequestedBy, ApprovedBy | UUID FK → User | |
| Reason, ThresholdExceeded | text/boolean | |
| DisposalMethod | enum(Resale/Scrap) | |
| SaleValue | decimal | |
| Status | enum | matches ApprovalRequest lifecycle |

**ApprovalRequest ("Workflow" — new, models v1.0 Section 12's "Workflow" entity)**
| Field | Type | Notes |
|---|---|---|
| RequestID | UUID PK | |
| Type | enum(DisposalApproval/ExpenseApproval/FuelAnomalyApproval) | |
| EntityID | UUID | polymorphic ref to Disposal/Fuel/etc. |
| RequestedBy, CurrentApprover | UUID FK → User | |
| Status | enum(Pending/Approved/Rejected/SLA_Breached/Escalated) | |
| SLADeadline | timestamp | |
| Remarks | JSON array | mandatory on decision (FR-WF-03) |

**Document (new)**
| Field | Type | Notes |
|---|---|---|
| DocumentID | UUID PK | |
| EntityType, EntityID | string/UUID | polymorphic |
| DocumentType | enum(RC/Insurance/Emission/BillPhoto/OdometerPhoto/Other) | |
| FileURL | string | Cloudinary/Supabase Storage URL |
| UploadedBy, UploadedAt | UUID/timestamp | |
| ExpiryDate | date, nullable | |
| Version | int | |

**Notification (new)**
| Field | Type | Notes |
|---|---|---|
| NotificationID | UUID PK | |
| RecipientUserID | UUID FK | |
| Type, Channel(Email/SMS/Push/InApp) | enum | |
| Message | text | |
| Status | enum(Pending/Sent/Failed/Read) | |
| TriggerEntity | string | |
| ScheduledAt, SentAt | timestamp | |

**AuditLog (new)**
| Field | Type | Notes |
|---|---|---|
| AuditLogID | UUID PK | |
| ActorUserID | UUID FK | |
| Action | string | |
| EntityType, EntityID | string/UUID | |
| BeforeState, AfterState | JSON | MySQL JSON column (replaces JSONB) |
| IPAddress, Timestamp | string/timestamp | |
| Remarks | text, nullable | |
| *(append-only: no UPDATE/DELETE grants at the DB role level)* | | |

**Settings (new)** / **Policy (new)**
| Entity | Key Fields |
|---|---|
| Settings | SettingID, Key, Value, Category, UpdatedBy, UpdatedAt |
| Policy | PolicyID, Name, DocumentURL, EffectiveDate, Category |

**ChargingSession (new, Phase 3 — Section 4.7)**
| Field | Type |
|---|---|
| SessionID | UUID PK |
| VehicleID | UUID FK |
| StartTime, EndTime | timestamp |
| EnergyConsumedKWh, Cost | decimal |
| LocationLat, LocationLng | DECIMAL(9,6) | plain columns, no spatial type — see Section 10.3 |

---

## 12. API Design Principles

- REST over HTTPS, versioned via URL path: `/api/v1/...`
- Auth: `Authorization: Bearer <JWT>` issued by Keycloak; every request scoped by `TenantID` claim in the token (never accepted as a client-supplied parameter, to prevent cross-tenant data leakage).
- Pagination: cursor-based (`?cursor=...&limit=...`) for all list endpoints, given `Trip`/`Fuel` tables' high row counts.
- Standard error envelope: `{ "error": { "code": "...", "message": "...", "details": {...} } }`.
- File uploads: client requests a pre-signed S3 URL from the relevant service, uploads directly to S3, then confirms with a `Document` metadata POST — avoids proxying large files through the API layer.

| Example Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/vehicles` | GET/POST | List/create vehicles |
| `/api/v1/vehicles/{id}` | GET/PATCH | Vehicle detail/update |
| `/api/v1/vehicles/{id}/trips` | GET | Trip history for a vehicle |
| `/api/v1/trips` | POST | Log a trip (Driver) |
| `/api/v1/fuel-entries` | POST | Log a fuel entry |
| `/api/v1/fuel-entries/{id}/approve` | POST | Accounts approval action |
| `/api/v1/maintenance` | GET/POST | Maintenance schedule/records |
| `/api/v1/compliance/{vehicleId}` | GET/PATCH | Compliance record |
| `/api/v1/disposal-requests` | GET/POST | Disposal workflow |
| `/api/v1/disposal-requests/{id}/decision` | POST | Approve/reject with remarks |
| `/api/v1/users`, `/api/v1/roles` | GET/POST | User/role management |
| `/api/v1/audit-logs` | GET | Read-only, filterable |
| `/api/v1/dashboards/{role}` | GET | Aggregated dashboard payload |

---

## 13. Workflow & State Machines

### 13.1 Vehicle Lifecycle

```mermaid
stateDiagram-v2
    [*] --> InAcquisition
    InAcquisition --> Active: Documents verified
    Active --> UnderMaintenance: Maintenance scheduled
    UnderMaintenance --> Active: Service completed
    Active --> DisposalRequested: Threshold exceeded or Admin request
    DisposalRequested --> DisposalApproved: Manager approves
    DisposalRequested --> Active: Rejected
    DisposalApproved --> Disposed: Sale/scrap completed
    Disposed --> [*]
```

### 13.2 Approval Request Lifecycle (Disposal / Expense / Fuel Anomaly)

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved: Approver acts within SLA
    Pending --> Rejected: Approver rejects
    Pending --> SLA_Breached: SLA deadline passes, no action
    SLA_Breached --> Escalated: Auto-escalate to next role
    Escalated --> Approved
    Escalated --> Rejected
    Approved --> [*]
    Rejected --> [*]
```

---

## 14. UX/UI Requirements

- **Information architecture** follows Section 9's per-role page lists (carried over from v1.0 Sections 9–10) unchanged in scope, refined with the RBAC matrix in Section 7.
- **Driver mobile app:** optimized for one-handed, <60-second trip/fuel logging; large touch targets; offline banner clearly indicating queued/unsynced entries; camera-first flow for odometer/bill photos.
- **Web app (Admin/Accounts/Manager/SuperAdmin):** dense data-table-first layouts for Admin/Accounts (bulk operations, filtering), card/chart-first layouts for Manager dashboards (glanceable status), form-heavy but wizard-guided flows for SuperAdmin configuration (role/permission setup, SLA thresholds) to reduce misconfiguration risk given how much downstream logic depends on these settings.
- **Design system:** Ant Design/Material UI (per v1.0) with a defined token set (color, spacing, typography) rather than raw component defaults, to keep a consistent identity across five distinct role experiences — see the `frontend-design` skill guidance for implementation.
- **Accessibility:** WCAG 2.1 AA (Section 9.6) — keyboard navigability for all web app flows, sufficient contrast, alt text for chart/dashboard data (not just visual).

---

## 15. Security, Privacy & Compliance

- **AuthN/Z:** Keycloak-issued JWTs; OAuth2 flows; SSO federation to Azure AD/Okta as external IdPs (Section 4.3, 10.3). MFA mandatory for Admin/SuperAdmin (Section 9.4).
- **RBAC/ABAC:** Enforced at the API Gateway (coarse-grained, role check) and at each microservice (fine-grained, attribute check — e.g., Driver can only read/write their own Trip records), backed by the `Role`/`Permission` tables (Section 11).
- **Encryption:** TLS 1.3 in transit, AES-256 at rest (all databases and file-storage buckets).
- **Audit trail:** Append-only `AuditLog` (Section 11.2), no application or admin-console path to mutate it; DB-level grants enforce this in addition to application logic (defense in depth).
- **Data privacy (DPDP Act 2023 — India only, Section 4.6):** explicit consent capture for driver PII at onboarding; data-principal access/correction/erasure request handling (subject to retention overrides for financial/audit records per Section 9.5); breach notification process defined in incident-response runbook (Phase 2 deliverable, tracked in Section 19). GDPR extensibility is out of scope (single-company, India-only deployment — see Section 19 Q4).
- **Single-tenant deployment:** no cross-tenant isolation concerns; application-layer ownership checks (e.g., Driver reads only their own records) are the primary access-control boundary.

---

## 16. QA Strategy & Test Plan

### 16.1 Test Levels
- **Unit:** per-service business logic (e.g., TCO computation, SLA-deadline calculation, anomaly-threshold checks) — target ≥80% coverage on core services.
- **Integration:** service-to-service via Kafka events (e.g., Vehicle status change → Notification sent → Audit logged), and DB-layer contract tests.
- **End-to-end:** critical user journeys per role (see 16.2), automated via Playwright (web) and Detox (mobile).
- **Non-functional testing:** load testing (target: sustained write throughput for Trip/Fuel at projected peak — e.g., all drivers logging end-of-day trips within a 2-hour window), penetration testing (Section 9.4), accessibility audit (axe-core automated + manual WCAG 2.1 AA pass), offline-sync conflict testing (explicit test matrix for Section 9.7 scenarios).

### 16.2 Critical Test Scenarios (non-exhaustive, illustrative of depth expected)

| Scenario | Why it matters |
|---|---|
| Driver logs a trip fully offline, reconnects after vehicle reassignment happened server-side | Validates Section 9.7 conflict policy doesn't silently corrupt data |
| Fuel entry with OCR amount >5% mismatch from manual entry | Validates FR-TF-03/FR-TF-05 anomaly routing, not silent acceptance |
| Disposal request SLA deadline passes with no Manager action | Validates FR-WF-02 auto-escalation actually fires (this is a scheduled-job correctness test, not just an API test) |
| Two Admins attempt to register the same registration number concurrently | Validates FR-VA-02 uniqueness constraint under race condition, not just app-layer validation |
| SuperAdmin attempts to view/query data belonging to another tenant via a crafted request | Validates tenant-isolation (Section 15) at both API and DB (RLS) layers |
| AuditLog entry attempted update via direct DB access with an application service account | Validates append-only enforcement at the DB grant level, not just app code |
| Vehicle retirement date auto-calculation when tenant's default vehicle-life policy changes mid-lifecycle | Validates Settings-driven computed fields don't retroactively corrupt already-set vehicle records |

### 16.3 Definition of Done (per requirement)
A requirement is "done" only when: acceptance criteria (Given/When/Then) pass as automated tests, an `AuditLog` entry is verified for any state-changing action, RBAC is verified (both allowed and denied role attempts tested), and — where applicable — the offline/sync and tenant-isolation implications have been explicitly considered (not just "not applicable" by default).

---

## 17. Release Plan / Roadmap

See Section 5.3 for phase scope. Suggested sequencing rationale:

1. **MVP** ships the full vehicle lifecycle loop (acquire → maintain → comply → cost-track) because that loop is the platform's baseline value proposition and is achievable without the workflow engine's full complexity (single-step approvals suffice at MVP).
2. **Phase 2** adds governance rigor (full Temporal-based approval chains, SLA escalation) and platform operability (tenant provisioning/billing) — required before the product can actually be sold to a second customer, not just piloted with one.
3. **Phase 3** adds the data-integrity upgrade (telematics) and EV support flagged as gaps in Section 4 — sequenced last because they carry hardware/integration dependencies and higher cost, but the data model is designed now (Section 11) so this doesn't require a schema migration later.

---

## 18. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Manual fuel/mileage entry undermines trust in TCO/cost analytics (Section 4.2) | High | High | Anomaly-flagging queue at MVP; telematics roadmap Phase 3 |
| Multi-tenant data leakage (cross-tenant access) | Low (if RLS implemented) | Critical | DB-layer RLS + API-layer filtering, explicit test coverage (Section 16.2) |
| Split-cloud complexity (if Section 4.3 recommendation not adopted) | Medium | Medium | Standardize on single cloud; document exception explicitly if a tenant requires otherwise |
| SLA/escalation logic silently fails (scheduled job doesn't fire) | Medium | High | Dedicated monitoring/alerting on the escalation job itself (Section 9.8), not just on user-facing symptoms |
| Offline sync conflicts corrupt vehicle-assignment data | Medium | Medium | Explicit conflict policy (Section 9.7) + test matrix (Section 16.2) |
| Regulatory non-compliance (DPDP Act) at launch | Medium | High | Legal review gating GA, not just MVP (Section 4.6, Section 15) |
| Scope creep from Phase 3 features pulled into MVP | Medium | Medium | Strict MoSCoW tagging (Section 8) enforced at sprint planning |
| Telematics vendor lock-in (Phase 3) | Low (Phase 3 only) | Medium | Design an abstraction layer so `Trip.Source=Telematics` records are vendor-agnostic at the data-model level (already reflected in Section 11.2) |

---

## 19. Open Questions Log — Decisions Required Before / During Build

| # | Question | Owner | Status | Decision Summary | Cross-ref |
|---|---|---|---|---|---|
| 1 | Confirm multi-tenant SaaS vs. single-enterprise deployment | Exec Sponsor / Product | **RESOLVED** | Single-company deployment confirmed; Tenant entity, TenantID columns, and Platform Operator role removed from build scope. | §4.1, §11 |
| 2 | Confirm MVP telematics scope: manual-only vs. anomaly-flagging vs. any telematics pilot | Product / Eng Lead | **RESOLVED** | Manual entry + photo upload is the permanent approach; anomaly-flagging queue (FR-TF-05) retained; FR-TF-06 telematics deprioritized indefinitely. | §4.2, §8.4 |
| 3 | Confirm single-cloud (AWS) standardization, or document tenant-specific Azure exception | Eng Lead / Infra | **RESOLVED** | Neither AWS nor Azure used; PlanetScale (MySQL DB) + Railway/Render (backend) + Cloudinary or Supabase Storage (file uploads). | §4.3, §10.3 |
| 4 | Confirm target market(s) for privacy compliance scope (India-only DPDP vs. also GDPR) | Legal / Compliance | **RESOLVED** | India only; DPDP Act 2023 sole compliance target; GDPR extensibility out of scope; INR hardcoded. | §4.6, §9.6, §15 |
| 5 | Confirm PostgreSQL+PostGIS vs. MySQL for transactional DB | Eng Lead | **RESOLVED** | MySQL confirmed (on PlanetScale); trip coordinates stored as DECIMAL(9,6) lat/lng column pairs; Haversine formula used in application code for distance anomaly checks. | §10.3, §11 |
| 6 | Confirm exact success-metric targets (Section 3.2) against real pilot customer baseline | Product | **Open** | | §3.2 |
| 7 | Confirm driver PII retention period post-employment-termination | Legal / Compliance | **Open** | | §9.5, §15 |
| 8 | Confirm whether Phase 2 custom-role feature is needed by launch customer or can slip | Product | **Open** | | §8.8 (FR-UM-02) |

---

## 20. Appendix

### 20.1 Glossary

| Term | Definition |
|---|---|
| TCO | Total Cost of Ownership — purchase + maintenance + insurance + fuel cost, net of disposal value |
| RTO | Regional Transport Office (India) — issuing authority for vehicle registration |
| Maker-checker-reviewer | Governance pattern requiring at least one independent approver for sensitive actions |
| RLS | Row-Level Security — database-enforced tenant data isolation |
| OBD-II | On-Board Diagnostics (v2) — standard vehicle data port used by telematics devices |
| DPDP Act | Digital Personal Data Protection Act, 2023 (India) |

### 20.2 Source Document Cross-Reference

This PRD preserves every module, role, page list, dashboard, and stack element named in `Fleet_Management_System_Ver1_0.pdf` unless explicitly superseded with rationale in Section 4 and Section 10.3. No scope was silently dropped.

### 20.3 Change Log

| Version | Date | Change |
|---|---|---|
| 1.0 | 14-Jul-2026 | Original concept note (source document) |
| 2.0 | 04-Aug-2026 | Converted to full implementation-ready PRD: added success metrics, multi-tenancy decision, expanded data model (Role/Permission/AuditLog/Settings/ApprovalRequest/Document/Notification/Tenant/ChargingSession), resolved cloud-vendor contradiction, added NFRs, security/compliance detail, API design, workflow state machines, QA strategy, phased roadmap, risk register, and open-questions log |

