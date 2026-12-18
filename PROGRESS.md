# CloudOptix progress

## Status — local implementation complete

The repository initially contained the three supplied project documents and an empty Git history/worktree for application code. Implementation follows the blueprint phases. All application sources, UI and template are original. FinOps-Bharat is credited as functional inspiration.

### Delivered

- Phase 1 — React/TypeScript/Vite dashboard with honest empty states, FastAPI health/status, locked dependencies, explicit injectable SDK boundary, disabled-by-default live configuration.
- Phase 2 — Random opaque sessions, external IDs and CSRF; secure cookie configuration and rotation; exact role namespace/account allowlist, temporary explicit platform profile, STS caller checks and scoped IAM GetRole trust check. No default credentials or live account calls. Idle/absolute expiry, disconnect and in-flight invalidation, per-session/account/IP/global limits.
- Core FinOps — monthly UnblendedCost with Decimal aggregation, service and billing-region breakdown, AWS estimated flags, explicit scan filters and consent, four evidence-based findings, bounded paginated inventory, cache-only GET/export, formula-safe CSV.
- Phase 3 — optional existing budgets and anomaly reads, metadata counts for NAT, ELBv2, RDS, DynamoDB, ECS, EKS, SNS, SQS and S3, Learn and manual alert guide. Lambda deferred because configuration responses can include environment variables; broader categories, embedded terminal, automated alerts/webhooks, carbon, multi-cloud and remediation deferred.
- Packaging — multi-stage non-root Dockerfile, loopback Compose, Nginx TLS example, pinned CI actions and a manual deployment review gate. README, security and threat model, IAM permission references, learning guide and rollback runbook.

## Local verification evidence (18 December 2026)

The supplied Windows host had Node v22.19.0/npm 10.9.3 and no installed Python on PATH or Docker. Downloaded the official Python 3.12.10 portable distribution into ignored `.python/` after an incomplete installer download, bootstrapped pip locally, and installed the explicit locked dependencies. No application configuration enables live AWS.

| Check | Exact command or equivalent local execution | Result |
| --- | --- | --- |
| Python dependency consistency | `.python/python.exe -m pip check` | No broken requirements found |
| Python lint | `.python/python.exe -m ruff check backend` | All checks passed |
| Backend tests | `.python/python.exe -m pytest backend -q` | **21 passed**, 1 upstream Starlette TestClient deprecation warning about httpx (no test failure) |
| Frontend type check | `npm.cmd run lint` (frontend) | Passed |
| Frontend tests | `npm.cmd test` (frontend, Node built-in runner) | **2 passed**, 0 failed |
| Production frontend | `npm.cmd run build` (frontend) | Passed, Vite 6.4.6, 29 modules, JS 207.22 kB / 65.17 kB gzip, CSS 8.04 kB / 2.55 kB gzip |
| npm dependency audit | `npm.cmd audit --cache ../.npm-cache` (frontend) | Found 0 vulnerabilities |
| Local HTTP smoke | Temporary Uvicorn process using `.python/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 18765 --workers 1 --no-access-log --no-proxy-headers` | Health JSON ok; disconnected and unavailable status; index 200; compiled JS 200; disconnected CSV 401, Cache-Control no-store, private. Process stopped after probe. |
| Docker build / container probe | Docker executable discovery | Unavailable on host; Dockerfile/Compose/CI authored, actual image build and container health pending |
| Git status | `git status --short --untracked-files=all`, `git diff --stat` | New application files are untracked, no commits or push |

Backend tests use a mocked adapter and Botocore Stubber, including two tenants, wrong ID/role/trust, stale and guessed sessions, cookie attributes, idle and absolute expiry, disconnect race, consent/Origin/CSRF, missing metrics, denied/empty/partial/paginated responses, throttled CE attempts, concurrent quota reservations, CSV injection, validation error privacy and zero disconnected AWS calls. An autouse fixture prohibits real AWS SDK endpoint requests. Metadata adapter API shapes and pagination are checked with the actual Boto3 service models. This is mocked evidence, with no real-account permission evidence.

The initial dependency audit identified vulnerable Vite and Vitest versions. Vite was upgraded to 6.4.6; the existing frontend model tests were migrated to the Node built-in test runner after Vitest's vulnerability remained in its recommended backport. FastAPI and Starlette were updated to 0.168.3 and 1.10.0 following official security advisories. The initial backend dependency-path failure was resolved by installing the full lock locally. Python dependency consistency passed; a separate Python vulnerability audit was not run. No security test was bypassed.

Direct package license metadata checked locally: FastAPI, pytest, Ruff, React, React DOM, Vite and Vite React plugin are MIT; Boto3 and TypeScript are Apache-2.0; Starlette and Uvicorn are BSD-3-Clause. This is a direct-dependency metadata check, not an exhaustive transitive license audit.

## Release acceptance and remaining approvals

- [x] Original implementation and empty disconnected state; zero real AWS calls by tests.
- [x] Mocked secure onboarding, exact trust, session isolation, cache-only GET and CSV, core findings and optional metadata/governance.
- [x] Local backend and frontend checks, production build and local HTTP smoke passed.
- [ ] Docker build and container probe on host with Docker, remote CI execution and image/base-image security review.
- [ ] Independently approved AWS pilot account, temporary platform role profile and expiration, request costs/regions, live IAM/STS/Cost Explorer/inventory verification, HTTPS and privacy review.
- [ ] VPS capacity/services/ports/domain/TLS/version, restricted deployment access and rollback approval; deploy only after separate authorization.

No AWS provisioning, real AWS API invocation, GitHub push, VPS access or deployment performed. Real cost data, AWS permission effects, actual template deployment, browser visual end-to-end behavior and deployed performance remain unverified. RAM quotas reset at restart and are application request limits, not durable billing caps. See README and docs for details.

## Verified portfolio claim

Implemented a local AWS FinOps workspace with cross-account read-only STS integration code, session isolation, bounded Cost Explorer reporting, resource evidence and CSV export. Created original Docker/CI configuration and deployment documentation. Verified through 23 passing mocked/backend and frontend tests, local production frontend build and local HTTP probes. Live-tested and deployed claims remain pending.

