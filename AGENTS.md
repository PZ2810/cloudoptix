# CloudOptix — Agent instructions

## Scope and priority
- Read CloudOptix-Project-Blueprint.md before implementing; it is the source of truth. Implement independent, original code and UI inspired by FinOps-Bharat functionality. Acknowledge inspiration; do not copy its unlicensed code/assets/branding.
- Core: external AWS account onboarding, read-only STS, session-bound cost dashboard, four waste findings, CSV, Docker and CI. Follow the release order. Do not overengineer.
- No Terraform, persistent database, paid AI, public fake demo requirement, managed AWS hosting or automated resource cleanup. No provisioning or remote deployment until separately approved. Real AWS calls also need explicit test-account approval.
- Work locally in this repo. Inspect before editing. Do not overwrite unrelated work or make secret-bearing commits.

## Security invariants
- A disconnected request must never call AWS with platform/owner credentials. Separate platform AssumeRole identity from scoped, per-session target clients. Never accept visitor access keys; no root/admin credentials.
- Generate unique external IDs server-side; validate exact target role namespace and account; require exact platform principal + external ID trust. Verify target identity. Use minimal explicit read actions only; no customer mutations.
- One worker and bounded RAM session store initially. Opaque random cookie, Secure in production, HttpOnly, SameSite; rotate on connect, enforce CSRF/Origin and TTL. Session/account-bound cache, no cross-tenant client/cache; clear on logout/expiry; discard in-flight results after invalidation.
- Fail closed when base identity absent or expires. No EC2 instance profile on VPS. Temporary local profile or separately approved workload identity for VPS; do not provision Roles Anywhere or PKI automatically.
- Never store tokens, account results, external IDs or webhook URLs in logs, browser persistent storage, Git, CI artifacts or screenshots. Use no-store/private API responses, HTTPS, robust input validation and strict same-origin policy.
- Explicit consent/POST for billable requests; GET/refresh/filter/export use cache only. Bound per-session/account/global/IP requests, concurrency/regions/pages/timeouts and memory. Count every Cost Explorer attempt, including pagination/retries. State RAM limits reset on restart; no billing-cap promises.
- No arbitrary outbound URL requests; webhook test deferred unless full SSRF safeguards implemented. No customer contents/secrets/message-body reads. Production connection disabled until operator approves identity and pilot review.
- Evidence over claims: distinguish actual costs from hypothetical savings, unavailable data from zero, and observed facts from estimates; no automated deletions or fabricated savings/CO2/metrics.

## Engineering
- React TypeScript/Vite, FastAPI/Boto3, Docker multi-stage, Nginx example, GitHub Actions. Keep AWS SDK behind injectable adapters; all CI runs are mocked/offline with no credentials/network to AWS.
- Prefer small focused modules, type validation, decimal money and explicit time zones, readable API errors and accessible UI. Lock dependencies; use official package sources and safe defaults. Keep Docker non-root, no public backend exposure or host socket.
- Test unit and API integration paths: connection failure, wrong external ID/role, two-tenancy isolation, expiry/disconnect race, denied/partial/empty data, pagination, missing CloudWatch metrics, CSV injection, quota and no disconnected AWS calls.
- Run lint, tests, production frontend build, Docker build/local health check where supported. Record command and results; report unavailable tools. Do not bypass failing security tests to ship.
- Keep README, docs, PROGRESS.md updated with scope, setup, cost/security limits, architecture, tests, deferred features and blockers. Clearly separate local/mock, approved live-test and deployed evidence.

## Deployment and external actions
- Prepare example config, deployment workflow (manual/approval gate) and rollback runbook only. No push, public publish, VPS access/change, live account connection, IAM policy creation or stack deployment unless separately authorized by owner.
- Before any future live work, request exact target, temporary credential approach, allowed API cost/regions and explicit approval. Before deployment, inspect VPS capacity/services/ports, approve domain/HTTPS and pinned version, preserve existing services and rollback plan.
- Report a final summary of implemented files, test evidence, limits and required operator decisions. Keep resume claims strictly factual.
