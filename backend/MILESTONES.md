# Milestone Plan

## Milestone 2: Integration-Ready Foundation

This milestone establishes a safe, portable foundation for connecting the backend to a frontend app and a Langflow-based AI workflow while keeping the system explicitly out of clinical or production-sensitive territory until the required governance and security work is complete.

## Objective

Turn the current backend foundation into a clean, staged integration layer that supports:
- a frontend app via a generic HTTP API contract
- optional Langflow integration behind a safe adapter
- durable storage planning for non-sensitive operational data
- security and configuration boundaries for future production deployment

## Scope

### In scope
- API contract definition and schema validation
- frontend/backend integration boundary
- Base44-safe adapter pattern
- Langflow adapter boundary and configuration model
- environment-based secrets and deployment config
- persistence decision for non-sensitive data
- auth/access scaffolding and routes protection design
- health, logs, and observability setup
- milestone validation and test coverage

### Explicitly out of scope
- clinical decision-making functionality
- patient data handling
- diagnosis, treatment, triage logic
- real user authentication or authorization in production without security review
- real Langflow deployment without explicit hardening and deployment approval
- production-grade persistence decisions for sensitive workloads

## Rules

1. The frontend must be decoupled from base-only assumptions.
2. All external integrations must be behind adapters and configuration.
3. No secrets or credentials may be committed to the repo.
4. No sensitive or patient data may be used before privacy, audit, and access-control requirements are defined.
5. Any Langflow use must be explicit and guarded by environment configuration.
6. The app must remain safe and clearly labeled as a development foundation until governance is complete.

## Workstreams

### 1) API Contract and Schema Design

Implement a clean, versioned API contract for all frontend-facing endpoints.

Goals:
- define request/response schemas
- standardize error responses
- keep the contract generic and portable
- avoid Base44 coupling in backend logic

Planned deliverables:
- `app/schemas/` package
- typed request/response models
- centralized error handling
- versioned endpoints and documentation

Acceptance criteria:
- all backend endpoints return a consistent JSON contract
- request validation is explicit
- frontend integration can work through URLs and typed payloads only

### 2) Frontend Integration Boundary

Create a clean boundary between the backend and any frontend application, including Base44.

Goals:
- keep the frontend as a separate app or adapter
- expose backend behavior through a generic API client layer
- allow the frontend to be replaced or moved without changing core backend logic

Planned deliverables:
- adapter module for frontend calls
- configuration for API base URL
- typed frontend request wrappers
- no hardcoded Base44 assumptions in backend

Acceptance criteria:
- frontend can call backend endpoints without repo coupling
- environment-based configuration handles deployment differences
- backend code remains reusable outside the Base44 app

### 3) Langflow Adapter Boundary

Prepare a safe integration layer for future Langflow use without enabling it by default.

Goals:
- isolate Langflow logic in one service
- protect secret handling via `.env` and deployment config
- define timeouts, retries, and failure handling
- keep the adapter inert unless explicitly enabled

Planned deliverables:
- `app/services/langflow_client.py`
- environment config entries for Langflow URL and API key
- safe fallback behavior when the service is unavailable
- explicit documentation of required contract and security review

Acceptance criteria:
- Langflow integration is disabled unless explicitly configured
- adapter errors are surfaced safely and do not crash the app
- service contract is documented before use in a live environment

### 4) Storage and Persistence Planning

Define the durable data layer for non-sensitive operational state.

Goals:
- move beyond the current in-memory LSM engine for real usage
- decide between SQLite and Postgres for the appropriate stage
- keep sensitive or patient data out of scope until governance is complete

Planned deliverables:
- storage decision document
- repository/database setup plan
- migration strategy
- schema boundaries for operational metadata versus future clinical data

Acceptance criteria:
- durable storage is planned for non-sensitive operations
- no patient or sensitive data is included in the current milestone
- storage design is documented before production use

### 5) Authentication and Access Scaffolding

Prepare the identity and access layer required for anything user-facing or external.

Goals:
- define user/session primitives
- plan role-based access boundaries
- protect routes and resources
- configure CORS and origin restrictions

Planned deliverables:
- auth abstraction layer
- role definitions
- protected endpoint patterns
- environment-based secret management

Acceptance criteria:
- auth boundaries are defined before external access is enabled
- unauthenticated access is limited by design
- secrets are not hardcoded or committed

### 6) Observability and Operational Safety

Ensure the app is observable and safe in deployment.

Goals:
- improve health and dependency monitoring
- standardize logs and error handling
- ensure a clear path for staging validation and rollback

Planned deliverables:
- structured logging configuration
- health checks for dependencies
- request correlation and diagnostics
- staging and release guidance

Acceptance criteria:
- failure modes are observable
- deployment can be validated safely in staging
- outages degrade predictably and without unsafe behavior

## Execution Order

1. API contract and schema design
2. frontend integration boundary
3. Langflow adapter boundary
4. environment config and secret governance
5. persistence decision and durable storage plan
6. authentication/access scaffolding
7. observability and staging validation

## Definition of Done

Milestone 2 is complete when all of the following are true:
- the backend exposes a clean, documented API contract
- the frontend integration is defined through a portable adapter boundary
- Langflow is isolated behind an explicit, safe service layer
- config and secrets are externalized
- durable storage planning exists for operational non-sensitive data
- auth/access scaffolding is defined before external use
- tests validate contract, config, and failure handling
- the repository remains clearly framed as an early-stage foundation, not a clinical system

## Notes

This milestone should not introduce clinical workflows, patient data handling, or production authorization assumptions. Its purpose is to create a safe and portable platform layer that can support future product development without violating the repository’s current safety boundaries.
