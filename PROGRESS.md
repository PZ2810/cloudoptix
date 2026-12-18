# CloudOptix Progress

## Status

Core local implementation, container packaging, and automated CI checks are complete and passing. All application code, UI, templates, and documentation are original; [FinOps-Bharat](https://github.com/pooja-bhavani/finops-bharat) is credited as functional inspiration.

### Delivered

- **Foundation & UI:** React/TypeScript/Vite dashboard with honest empty/disconnected states, FastAPI `/api/health` and `/api/connect/status`, locked dependencies, injectable AWS SDK boundary, and `LIVE_AWS_ENABLED=false` default.
- **Session & Cross-Account Onboarding:** Random opaque sessions, `sts:ExternalId` and CSRF tokens, cookie rotation on verify, strict role namespace/account allowlist, temporary explicit platform credentials (including UTF-8 BOM tolerance), STS caller checks, and scoped IAM `GetRole` trust verification. Idle/absolute TTLs, disconnect/expiry cleanup, in-flight invalidation, and per-session/account/IP/global limits.
- **FinOps Core & Extensions:** Monthly `UnblendedCost` with `Decimal` aggregation, service and billing-region breakdowns, AWS estimated flags, explicit scan consent, four evidence-based findings, bounded paginated inventory, cache-only GET/export, formula-safe CSV, plus optional Budgets, Anomalies, extended service counts, and Learn guide.
- **Packaging & Docs:** Multi-stage non-root `Dockerfile`, loopback `compose.yaml`, Nginx TLS example, pinned GitHub Actions CI, manual approval deployment gate, threat model, IAM permissions reference, learning guide, and deployment/rollback runbook.

## Verification Evidence

### Automated & CI checks

| Check | Command | Result |
| --- | --- | --- |
| Python lint | `python -m ruff check backend` | Passed |
| Backend tests | `python -m pytest backend -q` | Passed (mocked/stubbed AWS boundary) |
| Frontend type check | `npm run lint` (in `frontend`) | Passed (`tsc --noEmit`) |
| Frontend tests | `npm test` (in `frontend`) | Passed (2 tests, Node built-in runner) |
| Production frontend build | `npm run build` (in `frontend`) | Passed (Vite) |
| npm dependency audit | `npm audit` (in `frontend`) | 0 vulnerabilities |
| GitHub Actions CI & Docker smoke | `.github/workflows/ci.yml` on `ubuntu-latest` | Passed — includes `docker build` and container `/api/health` + `/` checks |

Backend tests cover two-tenant isolation, wrong External ID / role / trust policy, stale and guessed sessions, cookie flags, idle/absolute expiry, disconnect race, consent/Origin/CSRF, missing CloudWatch metrics, denied/empty/partial/paginated responses, throttled Cost Explorer attempts, atomic quota reservations, CSV formula-injection escaping, UTF-8 BOM credentials files, validation error privacy, and zero disconnected AWS calls. An `autouse` fixture blocks real AWS SDK network requests.

### Live pilot check (local HTTPS proxy)

- Verified end-to-end cross-account STS onboarding (`AssumeRole` + `ExternalId` + IAM `GetRole` + EC2 `DescribeRegions`) against a test AWS account (`ap-southeast-2`) via a local Caddy HTTPS reverse proxy and CloudFormation stack (`cloudoptix-readonly`), then disconnected and deleted the test stack.
- Public VPS deployment remains intentionally gated until host capacity/ports, domain TLS, and operator credential rotation are separately reviewed per [deployment.md](docs/deployment.md).

## Acceptance Checklist

- [x] Original implementation and empty disconnected state; zero real AWS calls in tests.
- [x] Mocked secure onboarding, exact trust, session isolation, cache-only GET and CSV, core findings, and optional metadata/governance.
- [x] Local lint, tests, production build, and GitHub Actions CI (including Docker build and container health probe) passed.
- [x] Supervised local HTTPS cross-account connection verified and cleaned up.
- [ ] Public VPS deployment and ongoing monitoring (manual gate in `.github/workflows/deploy.yml` and `docs/deployment.md`).
