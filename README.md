# CloudOptix

An original AWS FinOps workspace for cross-account, session-bound cost and inventory review. CloudOptix uses React/TypeScript, FastAPI, Boto3, CloudFormation, Docker and GitHub Actions.

**Current stage: local implementation with mocked AWS verification.** Live onboarding requires a separately approved temporary platform identity, HTTPS and an account allowlist. The disconnected interface never displays invented billing data.

## Run locally on Windows

Install Python 3.12 and Node 22.19.0, then open PowerShell in the repository.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/dev-requirements.txt
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
```

In a second PowerShell window, run:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open http://localhost:5173. Live connection is disabled by default, so the UI displays the onboarding instructions and an empty dashboard.

On the current Windows workspace, the verified portable Python runtime and compiled frontend already exist. From the repository root, start the same-origin app directly:

```powershell
$env:APP_ORIGIN='http://localhost:8000'
.\.python\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
```

Then visit http://localhost:8000. If port 8000 is occupied, select a free local port and update APP_ORIGIN to match. Health is at `/api/health`. Environment variables are documented in [.env.example](.env.example). They are read from the process environment; the file is an example.

For the same-origin production bundle, run `npm run build` from frontend, then start the API with `APP_ORIGIN=http://localhost:8000` and visit http://localhost:8000.

## Docker (local)

```powershell
docker compose up --build
```

Open http://localhost:8080. The example binds to loopback, uses a non-root process, one worker, resource limits, and health checks. See [deployment runbook](docs/deployment.md) for the separate future VPS gate.

## Architecture

```mermaid
flowchart LR
 B[Browser] -->|Same-origin HTTPS| N[Nginx]
 N --> P[FastAPI + React static bundle]
 P --> S[Bounded in-memory sessions and audit quotas]
 P -->|Explicit temporary platform identity| T[STS AssumeRole]
 T -->|Short-lived target credentials| R[Customer read-only role]
 R --> C[Cost Explorer]
 R --> I[EC2, CloudWatch and metadata inventory]
 R --> G[Budgets and anomaly reads]
 U[Visitor console] -->|Manual stack creation/removal| R
```

The platform principal can assume only approved customer role ARNs. Every read uses the explicit target credentials. The server validates the assumed identity, verifies the exact customer role trust through a scoped IAM GetRole call, and discovers enabled regions. The app uses one worker and memory-only session/cache state. No default owner-account fallback, persistent database, customer access keys, or background scans.

## Connect an AWS account (future approved pilot)

1. Review the privacy and cost disclosures on Connection.
2. Generate and download the session-specific CloudFormation template. Its exact approved principal and random external ID establish the cross-account trust condition.
3. In your own AWS console, create a CloudFormation stack using the template. Acknowledge named IAM resources. Copy the RoleArn output.
4. Enter the ARN in CloudOptix. Verification uses STS and EC2 region discovery. A successful connection rotates the session cookie.
5. Select up to two enabled regions, date scope, thresholds, optional extended inventory/governance and explicitly consent to the audit.
6. Review monthly actual spend, service and billing-region breakdowns, resource evidence, incomplete/unknown states and CSV.
7. Disconnect, then remove the role stack yourself when no longer needed. CloudOptix discards its temporary credentials and cached results. AWS STS credentials may remain valid until expiration.

The template grants exact metadata read actions; see [AWS permissions](docs/aws-permissions.md). The operator must approve the account, identity and request budget before testing.

## Features and limits

- Six months maximum of monthly UnblendedCost, grouped separately by service and billing region; date bounds use UTC and end-exclusive dates. Amounts are calculated with Decimal and grouped by currency. Estimated and partial responses remain visible. Service and region queries represent account-wide billing, while inventory is limited to selected regions.
- Four evidence-based checks: unattached EBS, unassociated EIP, old owner snapshots, and low-CPU running EC2 (7 days, at least 152 of 168 hourly datapoints). Findings are review candidates. No resource-level cost estimates or automatic remediation.
- Optional metadata counts for NAT gateways, ELBv2, RDS, DynamoDB, ECS/EKS clusters, SNS/SQS and general-purpose S3 buckets. Existing budgets and recent anomalies are optional. Learn includes safe CLI guidance and manual AWS alert setup.
- Audit POST with explicit consent. GET, filters and CSV serve only cached data. Limits: 5 CE attempts per audit, 10 per account per UTC process day, 50 global; at most two audits/account/hour and 15-minute cooldown. Other calls limited to 100 attempts/audit, 90-second admission deadline, 3 pages/operation, 300 items/operation, 20 CPU checks per region, two concurrent jobs and 64 sessions.
- The primary billing-view Cost Explorer rate cited by the blueprint is $0.01/request/page. Five attempts can represent $0.05 of primary-view cost-query charges. Other services may charge, and pricing can change. Limits reset on restart and are application request limits, not AWS billing caps. Review [AWS pricing](https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/) before live use.
- Session cookie is opaque, HttpOnly, SameSite Strict, Secure in HTTPS mode. Idle TTL is 15 minutes, absolute TTL 60 minutes, and assumed-role duration 15 minutes. No automatic re-assumption. Explicit disconnect/expiry clears server state; browser tab close is unreliable. No private analytics, persistent browser storage or access logs.
- Absent and incomplete data are shown as unavailable/partial. No savings or CO₂ estimates. Lambda inventory is deferred because ListFunctions can return environment configuration. Additional categories, automated cleanup, webhook tests, terminal labs, multi-cloud and carbon analytics are deferred.

## Verification

```powershell
.\.venv\Scripts\python.exe -m ruff check backend
.\.venv\Scripts\python.exe -m pytest backend -q
Set-Location frontend
npm run lint
npm test
npm run build
```

Tests stub the AWS boundary and prevent real SDK network requests. See [PROGRESS.md](PROGRESS.md) for actual local evidence and remaining gates. CI is configured for those checks and a container smoke test.

## Security and operation

[Threat model and review](docs/security.md) · [AWS permissions](docs/aws-permissions.md) · [Deployment and rollback](docs/deployment.md) · [Learning guide](docs/learn.md)

CloudOptix is independently implemented. Functional inspiration: [FinOps-Bharat](https://github.com/pooja-bhavani/finops-bharat). The project blueprint found no verified reuse license, so no reference source code, assets, UI or branding were copied.

## Portfolio talking points

- Developed a local cross-account cost review platform with explicit temporary STS credentials, scoped role onboarding and in-memory session isolation.
- Built Cost Explorer reporting, read-only resource checks, bounded audit requests and formula-safe CSV.
- Prepared container packaging, CI checks and an approval-gated VPS runbook.
- Local mock evidence and deployment evidence remain distinct. See PROGRESS.md for verified checks.


