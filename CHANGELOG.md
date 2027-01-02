# Changelog

## 1.14.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.13.1 — S256 PKCE test coverage
### Added
- S256 PKCE code_verifier verification test coverage in `test_pkce_code_verifier_s256_verified`
- Test verifies S256 method: code_verifier hashed with SHA-256 and compared to stored code_challenge
- Test confirms mismatched code_verifier is rejected for S256 method

## 1.13.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.12.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.11.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.10.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.9.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.8.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.7.0 — work-in-progress checkpoint

### Fixed
- OIDC PKCE: code_verifier verification now present in callback endpoint source code

Partial code published for continued development. Known issues: STATUS.md.

## 1.6.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.5.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.4.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.3.0 — work-in-progress checkpoint (2026-11-09)

### Added
- Self-suspend cooperative workflow for actors
  - Added `suspend_timer_seconds` and `timer_started_at` fields to Actor model
  - Updated pause endpoint to accept optional timer for auto-escalation
  - Added background task that checks for expired pause timers every 30 seconds
  - Auto-escalates PAUSED actors to SUSPENDED when timer expires
  - Timer fields cleared on resume or escalation

### Tests
- Added 3 tests for self-suspend workflow:
  - Timer escalation from PAUSED to SUSPENDED
  - Pause without timer (no auto-escalation)
  - Pause with zero timer (no auto-escalation)
- All 37 backend tests passing
- All 19 frontend tests passing

## 1.2.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.1.1 — test fixes checkpoint (2026-11-02)

### Fixed
- Frontend test suite: all 19 tests now passing
  - Added missing component imports (Button, Badge) in components.test.tsx
  - Fixed Card test to verify correct element classes
  - Added data-testid to Modal backdrop for reliable testing
  - Corrected useAuth hook tests to match actual initial loading behavior
  - Removed duplicate API mock that caused test failures

### Verified
- Backend: 34 tests passing
- Frontend: 19 tests passing

## 1.1.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.0.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-10-22

### Added
- Initial release of Orbit Console for Agent Substrate
- Actor lifecycle management (create, pause, resume, commit, revert, dump)
- Validated state machine transitions: RUNNING ↔ PAUSED ↔ SUSPENDED ↔ CRASHED
- Snapshot management with full/data scopes and tagging
- Telemetry dashboard with bounded cardinality metrics
  - `ate.actors` gauge by status × template
  - `ate.actor.crashes` counter by template
  - State transition tracking
- OIDC authentication with Keycloak (PKCE flow)
- Role-based access control (viewer, operator, admin)
- React + TypeScript + Vite frontend with responsive UI
- FastAPI + SQLAlchemy backend with SQLite/PostgreSQL
- Docker Compose with Keycloak, backend, frontend
- CI/CD pipeline with backend/frontend tests and Docker builds

### Security
- JWT-based authentication with HS256
- PKCE authorization code flow
- CORS configured for frontend origin
- Non-root Docker users
- Health checks on all services

### Known Limitations
- Demo mode uses plain PKCE challenge (S256 recommended for production)
- Token stored in localStorage (httpOnly cookie preferred for production)
- SQLite default; PostgreSQL recommended for production
- Rate limiting not implemented
- SAML broker configuration documented but not tested
