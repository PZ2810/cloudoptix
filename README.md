# CloudOptix

An original AWS FinOps workspace for cross-account, session-bound cost and inventory review, built with React/TypeScript, FastAPI, Boto3, CloudFormation, Docker, and GitHub Actions.

Live AWS connections are disabled by default (`LIVE_AWS_ENABLED=false`) and require HTTPS, an explicit temporary platform IAM identity, and an account allowlist. Disconnected sessions never invoke AWS APIs or display synthetic billing figures.

## Run locally

Prerequisites: **Python 3.12** and **Node 22**.

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/dev-requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. With `LIVE_AWS_ENABLED=false`, the UI shows the onboarding instructions and an empty dashboard.

For a same-origin production bundle, build the frontend and run the API on `http://localhost:8000`:

```powershell
cd frontend
npm run build
cd ..
$env:APP_ORIGIN = "http://localhost:8000"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
```

Environment variables are documented in [.env.example](.env.example). They are read from the process environment (`.env` files are not loaded automatically). Health is at `/api/health`.

## Docker

```powershell
docker compose up --build
```

Open `http://localhost:8080`. The Compose service binds to loopback (`127.0.0.1`), runs as a non-root user with one worker, drops capabilities, enforces a read-only root filesystem, and defines resource limits and a health check. See the [deployment runbook](docs/deployment.md) for the approval-gated VPS setup.

## Architecture

![CloudOptix Architecture & AWS Integration](docs/architecture.jpg)

<details>
<summary>Mermaid diagram</summary>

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

</details>

The platform principal can assume only allowlisted customer role ARNs. Every read uses explicit short-lived target credentials. On verification, the server validates the assumed identity, verifies the exact customer role trust policy via a scoped IAM `GetRole` call, and discovers enabled regions. Session state, temporary credentials, and audit results live strictly in single-worker process RAM—no owner-account fallback, persistent database, visitor access keys, or background scans.

## Connect an AWS account (HTTPS / live mode)

1. Review the privacy and cost disclosures on **Connection**.
2. Generate and download the session-specific CloudFormation template (`cloudoptix-role.yaml`). Its platform principal ARN and random `sts:ExternalId` establish the cross-account trust condition.
3. In your AWS Console (**CloudFormation**), create a stack from the template, acknowledge named IAM resources, and copy the `RoleArn` output.
4. Paste the ARN into CloudOptix. Verification checks STS + IAM role trust + enabled regions, then rotates the session cookie.
5. Select up to two enabled regions, date scope, thresholds, optional extended inventory/governance, and explicitly consent to the audit.
6. Review monthly actual spend, service and billing-region breakdowns, resource evidence, incomplete/unavailable states, and CSV export.
7. Disconnect, then delete the CloudFormation stack when no longer needed. CloudOptix discards its temporary credentials and cached results immediately.

The template grants exact metadata read actions; see [AWS permissions](docs/aws-permissions.md).

## Features and limits

- **Billing overview:** Up to 6 months of monthly `UnblendedCost`, grouped separately by service and billing region using UTC end-exclusive bounds, `Decimal` aggregation, and explicit currency grouping. Estimated and partial responses remain visible.
- **Four evidence-based findings:** Unattached EBS volumes, unassociated Elastic IPs, aged owner snapshots, and low-CPU running EC2 instances (7-day hourly mean with at least 152 of 168 datapoints). Findings are review candidates—no fabricated savings or automated cleanup.
- **Extended inventory & governance (optional):** Metadata counts for NAT gateways, ELBv2, RDS, DynamoDB, ECS/EKS clusters, SNS/SQS, and general-purpose S3 buckets, plus read-only AWS Budgets and Cost Anomalies. **Learn** provides safe read-only CLI examples and manual alert setup guidance.
- **Quotas & consent:** Audits require an explicit `POST` with consent; `GET`, filtering, and CSV export serve only cached session results. Limits: 5 Cost Explorer attempts/audit, 10/account/UTC day, 50/day globally; max 2 audits/account/hour with a 15-minute cooldown; 100 total calls/audit, 90s admission deadline, 3 pages/operation, 300 items/operation, 20 CPU checks/region, 2 concurrent audit jobs, and 64 active sessions.
- **Cost notice:** Cost Explorer charges [$0.01 per primary billing-view request/page](https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/) (up to \$0.05 for 5 attempts). In-memory limits reset on restart and are application request guards, not AWS billing caps.
- **Session privacy:** Opaque random cookie (`HttpOnly`, `SameSite=Strict`, `Secure` in HTTPS mode), 15-minute idle TTL, 60-minute absolute TTL, 15-minute assumed-role duration, formula-injection-safe CSV export, no browser persistent storage, and `Cache-Control: no-store, private`.
- **Intentional exclusions:** Lambda inventory (because `ListFunctions` can expose environment configuration), automated cleanup, webhook tests (SSRF surface), embedded terminals, carbon estimates, and multi-cloud support.

## Verification

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m ruff check backend
.\.venv\Scripts\python.exe -m pytest backend -q
cd frontend
npm run lint
npm test
npm run build
```

Backend tests use Botocore `Stubber` and mocked adapters with an `autouse` fixture blocking real AWS SDK endpoint calls. GitHub Actions ([ci.yml](.github/workflows/ci.yml)) runs all lint, test, production frontend build, Docker build, and container `/api/health` smoke checks on every push. See [PROGRESS.md](PROGRESS.md) for verification details.

## Security and operations

[Threat model and review](docs/security.md) · [AWS permissions](docs/aws-permissions.md) · [Deployment and rollback](docs/deployment.md) · [Learning guide](docs/learn.md)

CloudOptix is independently implemented. Functional inspiration: [FinOps-Bharat](https://github.com/pooja-bhavani/finops-bharat) (no verified reuse license in its root, so no source code, assets, UI, or branding were copied).
