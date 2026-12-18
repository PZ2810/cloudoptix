# CloudOptix — AWS FinOps Platform
**Final reference-aligned blueprint | v2.0 | 18 December 2026**

Owner: Pranav Zhawar  
Status: Approved direction from conversation; implementation and deployment have NOT started. This supersedes the personal-dashboard architecture in v1.0.

## 1. Objective

Build an original, publicly accessible web application that lets visitors connect their own AWS account, review real billing and cloud inventory, recognize potential cost waste, and export findings. The application will run on the owner's existing Linux VPS, not on AWS compute. No Terraform, permanent database, paid AI, or synthetic public demo requirement.

The primary outcome is a working, independently verifiable portfolio project demonstrating AWS IAM, CloudFormation, STS, Cost Explorer, Python, containers, Linux, security and CI/CD.

## 2. Reference inspection and licensing

Reference: https://github.com/pooja-bhavani/finops-bharat (master; observed head short SHA be2653d on 18 Dec 2026).

Evidence reviewed: GitHub root file tree, README, backend directory and source views for connect.py, scanner.py, main.py and Dockerfile. The browser exposed selected relevant sections; this is not an exhaustive audit or runtime test.

| Area | Observed in reference | CloudOptix design |
|---|---|---|
| Frontend | React/Vite, JavaScript/CSS, executive overview, audit, governance, learning content | Original React/TypeScript/Vite interface |
| Backend | FastAPI/Boto3; connect, scanner, governance, metrics, compliance, greenops and multicloud modules | Original FastAPI/Boto3 modules, AWS-first |
| Authentication | External ID derived for browser; signed role cookie; short-lived assumed-role session cached in process | Server-managed short-lived session, opaque cookie, random external ID, exact trusted principal |
| Data API | Account, enabled regions, scan and billing endpoints; connection start, verify, status, disconnect | Equivalent capabilities; any billable operation must be explicit POST |
| Scanner | Broad inventory across EC2, storage and other AWS services | Prioritize four documented waste checks, then expand inventory |
| Billing | Cost Explorer queries; six-month history documented | Real Cost Explorer data, limited date scope, partial/empty handling |
| Privacy | README describes session-only scan results; source shows signed cookies can retain connection metadata longer | Bounded in-memory data only; explicit disconnect and expiry; no persistent customer information |
| Default server account | Source has optional server-account/demo paths and protection middleware | No ambient/default owner-account fallback, even in development |
| Docker | Multi-stage Node build and Python runtime serving compiled frontend | Original non-root container, same-origin static frontend and API |
| CI/CD | Workflow directory and documented Beanstalk pipeline | GitHub Actions CI and manual gated VPS deployment recipe |
| Governance | README has Slack/Teams webhook tests and instructions for configuring AWS anomaly alerts | Read-only budgets/anomaly visibility plus user-operated alert setup guide; optional restricted webhook test after security review |
| Learning | README describes embedded third-party terminal labs | Original short FinOps/AWS CLI learning guides; do not copy or embed labs without permission |
| GreenOps / multi-cloud | Module names observed; README mentions carbon estimates | Deferred unless evidence/methodology is available; no unsupported CO2 or multi-cloud claims |

The scanner source lists NAT gateways, ELB, RDS, Lambda, DynamoDB, EKS, SQS, SNS, ECS, ElastiCache, API Gateway, Step Functions, Kinesis, Secrets Manager metadata, ECR, CloudFormation, tagging fallback and S3 beyond core EC2/EBS inventory. Those are expansion targets, not a claim that every reference feature was independently tested or that all are required to ship v1. Reference README also describes stale snapshots and low-utilization detection; inspect actual implementation separately if deeper parity is needed.

**License finding:** Public repository and README describes it as open source, but its visible root file list shows no LICENSE/COPYING file and no license badge was observed. Direct LICENSE and API lookups were unavailable. No explicit reuse license was verified. Public visibility does not itself grant permission to distribute copied source. Build independent code and a visually distinct interface, acknowledge inspiration in README, and do not copy source, assets, text, or branding unless a verified license or written permission allows it. Check dependency licenses separately. GitHub's guidance: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-a-repository/licensing-a-repository

## 3. User journey

1. Visitor visits HTTPS site. Disconnected dashboard shows an honest empty state, no AWS API calls or simulated figures.
2. Selects Connect AWS and reviews exactly what is read, potential AWS request charges, and privacy notice.
3. Backend starts a short-lived session and generates an unpredictable external ID. Visitor downloads the CloudFormation template (or uses an approved quick-create link when template hosting is available).
4. Visitor personally creates the read-only role in their own AWS account; CloudFormation outputs the role ARN.
5. Visitor supplies only the role ARN; backend validates it and verifies AssumeRole using the session-specific external ID and its own restricted AWS identity. Verify assumed account with STS GetCallerIdentity. Never request visitor access keys/passwords.
6. Visitor explicitly selects scan region(s) and presses Run audit after disclosure of estimated call limits; cost and resource data appear in their own session.
7. Visitor views service/region spend, findings, caveats and CSV. Refreshes/filtering use session cache; new scans require deliberate request and cooldown.
8. Disconnect or expiry removes stored connection, credentials, results and queued work. Guide visitor to remove their CloudFormation role if no longer needed. Existing STS credentials may remain technically valid until expiration/revocation, so never expose them and discard them on disconnect. Browser-tab closure cannot reliably notify server; enforce short idle and absolute TTLs.

## 4. Architecture

```mermaid
flowchart TD
    C[Visitor browser] -->|HTTPS and secure session cookie| N[Existing VPS Nginx]
    N --> A[CloudOptix container: static React and FastAPI]
    A --> S[Bounded in-memory session store and quota counters]
    A -->|Restricted server identity| T[AWS STS]
    T -->|AssumeRole with unique ExternalId| R[Visitor's read-only IAM role]
    R --> CE[Cost Explorer]
    R --> EC[EC2 / EBS / Elastic IPs / snapshots]
    R --> CW[CloudWatch metrics]
    R --> BG[Budget and anomaly read APIs when approved]
    U[Visitor AWS console] -->|User creates/removes stack| R
    G[GitHub Actions CI] --> I[Versioned container image]
    I -. approved future deploy .-> A
```

### VPS identity is a real dependency

Unlike the reference hosting, a non-AWS VPS does not receive an EC2 instance role. The visitor's IAM role alone is not enough to call AssumeRole: CloudOptix must first authenticate its own restricted AWS principal.

- Local development: use an already configured temporary AWS CLI profile or credential provider. Keep real AWS integration OFF by default; tests use mocks.
- VPS production: prefer a short-lived workload identity such as IAM Roles Anywhere with an existing trusted external CA and restricted role, subject to separate setup approval and cost review; do not create a paid CA. Use a securely provided, operator-managed temporary credential profile for a limited-duration pilot if suitable. Do not assume unattended refresh works without testing.
- The CloudOptix principal has only sts:AssumeRole on narrowly named/path-scoped customer roles as required (and any minimal identity check); no broad AWS read, write, or administrator access. Trust exact principal ARN rather than an entire account where supported; a principal policy alone is insufficient without the matching customer trust policy and external ID. Reject wildcard/unexpected role names, account/partition inconsistencies and user-specified endpoint URLs.
- Customer IAM role contains precisely the read actions needed for enabled integrations and trust condition sts:ExternalId; scope resources/conditions where supported. Do not use AdministratorAccess or generic ReadOnlyAccess as a shortcut. If temporary platform identity expires, fail closed with connection unavailable; never switch to owner account. Verify role-policy action names against current AWS service authorization docs when implementing.
- No credential provisioning, certificate creation, stack launch or deployment is authorized by this blueprint. The operator must approve the identity approach before the first live pilot.

## 5. Functional scope

### Release A: required working FinOps core

- Overview: actual six-month cost trend, current/previous month, service breakdown, billing currency, metric definition (e.g. UnblendedCost), date range and AWS Estimated flag; use decimal amounts. Cached results with timestamp, partial data warnings and no false zero on missing response.
- Settings/connection: connect, verify, status, disconnect and instructions for role deletion; one connected account per session, many isolated concurrent sessions.
- Inventory: region selection (default one region; explicit bounded additional regions), enabled region validation, pagination and partial errors.
- Findings:
  - EBS volumes whose AWS state is available/unattached.
  - Allocated Elastic IP addresses not currently associated.
  - Owner-owned old snapshots above a configurable age threshold; review retention/AMI dependencies.
  - Running EC2 with sufficiently complete CPU metric history below a configurable threshold over a stated period; missing data is unknown, not idle.
- Findings table: resource type, region, state, evidence, last observed, recommended review and risk notes; no write/delete/stop/reconfigure buttons. Creation age may be available; do not represent creation time as time unattached without evidence.
- Cost opportunities: transparent region/usage/price assumptions if verified, otherwise "Not estimated". Distinguish actual AWS charges from potential future savings. Do not imply every idle resource is billable or safe to delete; do not double-count related findings.
- CSV from current session only, escaped against formula injection; no credentials, external ID or unrelated tenant details.
- Empty, loading, expired, forbidden and incomplete states. No public data until connected.

### Release B: reference-aligned breadth (after core works)

- Additional resource inventory: NAT gateways, load balancers, RDS, Lambda, DynamoDB, ECS/EKS, SNS/SQS, S3 and optional remaining service categories observed in source. Expand one read-only adapter and its tests at a time; inventory is not itself a waste finding. No reading object contents, secret values, function code, message bodies or customer data.
- Budgets/anomalies: list existing configured budgets, relevant actual vs threshold usage and anomalies where supported by documented read APIs. Label unavailable/unconfigured/permission denied; never create monitors or subscribe on behalf of user. Provide original guide for users to manually set their notifications in AWS.
- Alert test: reference documents Slack/Teams test, not automatic relaying. For initial delivery, prefer guide only. Optional test implementation requires explicit user action, strict fixed provider host/path validation, HTTPS, no redirects, private/reserved address rejection and safe DNS/egress, no stored URL/logging, timeout/size limits, quota and no AWS account details in message. If these safeguards cannot be validated, keep it deferred.
- Original Learn section: introductory FinOps, IAM, billing and read-only CLI examples (no automated cleanup labs). An embedded terminal is not necessary and is intentionally deferred.
- Sustainability/carbon indicator only after sourcing a defensible method and explicit uncertainty; no fabricated avoided emissions. Multi-cloud not required. Record all deferred features honestly in README.

## 6. Session, privacy and security design

- One FastAPI worker/replica initially; small concurrency-controlled in-memory session store. Cookie is random opaque ≥128-bit session ID, HttpOnly, Secure in production, SameSite Lax/Strict and limited lifetime. Regenerate after connection; keep external ID bound to original validated session. Use strict same-origin CORS, CSRF token and Origin check on state-changing/paid endpoints. HTTPS required for public live mode.
- Session defaults: 15-minute idle, 60-minute absolute maximum. Request STS sessions no longer than needed, normally 15 minutes, subject to AWS minimum/role limits. Do not silently renew or scan after expiry; reconnect with informed consent. Clear results, credentials, role and external ID on disconnect/expiry; stale work cannot populate new sessions. Server restart destroys connection/session, never silently reconnects. Explicit reauthorization required.
- Session authority is server-side; client cannot set another account, role, external ID, region outside allowlist, cache key or credential. External ID is unpredictable and uniquely generated for each connection. Cache binding includes owner session, role/account and query fingerprint. Never use globally cached tenant sessions or mutable default boto3 clients for customer reads.
- All account-bearing routes require authorized session; return 401/403 for disconnected or invalid requests. Public pages, health/status and template endpoints never access live customer or platform AWS data. GET routes and polling only read existing authorized cache; paid scans use explicit POST and consent.
- No permanent customer DB, no credentials in cookies/client state/browser storage/logs, no public screenshots of private data, no persistent scan cache. Cache-Control no-store for sensitive responses; prevent proxy caching. Clear UI on expiry/disconnect; no analytics collecting billing or credentials. Set content security policy, X-Content-Type-Options, referrer policy and frame restrictions.
- Production discovery disabled until base workload identity is verified and local tests, security review, privacy notice and controlled pilot are complete. Use invite/account allowlist for initial pilot; unrestricted public onboarding is a later explicit approval gate, not an automatic launch condition.

## 7. Cost-control and capacity limits

Local visitors/disconnected users should invoke zero AWS calls. Connected visitor's calls are made with their assumed AWS role; their account generally bears applicable billing data/API charges, subject to service-specific terms. Platform identity bootstrap/ST​S infrastructure, VPS traffic and logs may have their own costs. Never promise all AWS usage is free.

Cost Explorer currently charges USD 0.01 for each primary billing view request/page. Custom billing views may cost more per source. Query the primary view only initially, use monthly granularity, and do not enable paid hourly granularity. Source: https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/

Starting pilot limits, configurable downward:
- One explicit audit per account/session per 15 minutes; strict per-account rolling limit in process (e.g. 2 cost audits per hour); no background polling or scheduled audit.
- Reserve page/attempt budget before each Cost Explorer request: at most 5 attempts/page calls per audit (USD 0.05 illustrative primary-view maximum), 10 per account per process day, 50 globally per process day. Disable implicit SDK retries for this client or account for every actual retry; document and test.
- Budget counters remain in RAM and reset on restart; not durable billing caps. Add global and IP rate limits, pending session and concurrency caps, request/time deadlines, fixed page/item and region limits, bounded cache/memory and TTL eviction. Fail closed on limits. No repeat calls on render, filter, export or GET. Explicit consent on scans and show actual attempt count.
- A 15-minute session cache is sufficient for a portfolio; within session re-use results. Do not rescan on browser refresh. No persistent database or scheduled refresh. Users can disconnect anytime.
- Estimate AWS charge exposure transparently and direct users to own budgets/alerts; alerts do not impose a spending cap. No new EC2, Elastic Beanstalk, RDS, queues, managed cache, NAT gateway, AWS-hosted AI, or paid CA.
- Existing VPS only if capacity/bandwidth is sufficient. Review host RAM/disk/ports and conflicts before approving deployment.

## 8. Technical design

Stack: React + TypeScript + Vite; Python 3.11+ / FastAPI / Boto3; Node LTS chosen and pinned during build; pytest and a frontend test runner; Docker multi-stage; Nginx and TLS; GitHub Actions.

One original container serving static compiled frontend and same-origin API; local development can use Vite proxy. Example routes (adapt names without changing security):
- POST /api/connect/start — create session, return template instructions/external ID; no target account calls.
- POST /api/connect/verify — restricted AssumeRole and GetCallerIdentity; bind successful connection.
- GET /api/connect/status — local status only.
- POST /api/connect/disconnect — clear session.
- GET /api/template — original role template/download for current session; no provisioning.
- POST /api/audits — explicit region/date selection and bounded cost/resource scan.
- GET /api/audits/current — authorized cache, no AWS calls.
- GET /api/audits/current/export.csv — authorized cached result.
- GET /api/health — non-sensitive app liveness only.
- Optional budgets/anomalies included in explicit scan, not separate unbounded GET.

Repository:
```text
cloudoptix/
  AGENTS.md
  CloudOptix-Project-Blueprint.md
  Codex-Implementation-Prompt.md
  README.md
  PROGRESS.md
  frontend/     # original UI
  backend/      # API, auth, session, budgets, cost, scanner, tests
  infra/        # customer-role CloudFormation; VPS proxy example
  docs/         # setup, threat model, cost, deployment, learning
  .github/workflows/ci.yml
  .github/workflows/deploy.yml   # disabled/manual gated example
  Dockerfile
  compose.yaml
  .env.example
  .gitignore
```

Use lockfiles/pinned dependencies, non-root container, healthcheck, restricted permissions, read-only filesystem where practical and memory limits. No public backend port on VPS; existing Nginx routes to loopback or isolated Docker network. No host Docker socket inside app.

## 9. Implementation and acceptance

**Phase 1:** scaffold, frontend, session middleware, role template, mocked STS and Cost Explorer/inventory adapter tests.  
**Phase 2:** four findings, cost dashboard, CSV, scan limits and two-session adversarial tests.  
**Phase 3:** budget/anomaly read adapters and learning guide; optional wider inventory; Docker build, CI, deployment/rollback documents.  
**Phase 4 (separate future approval):** confirm VPS identity and customer CloudFormation role, do minimal test-account live calls, verify connection and disconnect, inspect VPS capacity, review privacy/security, then deploy only after approval.

Target: 2–3 focused days for the core local build, possibly longer for full live integration, breadth, and safe public deployment. Do not rush paid resource setup.

Release gates:
- [ ] No unlicensed reference code/assets or copied visuals.
- [ ] Disconnected visitor has no AWS calls, no synthetic spend.
- [ ] Correct IAM trust and policy tested with two distinct mocked accounts; wrong external ID, role/account mismatch, tampered/stolen/stale IDs, expiry, and cross-session cache/CSV leakage rejected.
- [ ] No owner AWS fallback, no broad ambient reads, no mutation actions.
- [ ] Date/currency, pagination/empty, access denied, partial, throttling, retry and cost-quota handling tested.
- [ ] CSV safe; disconnect cancels/discards in-flight results; no post-disconnect reuse.
- [ ] CI tests, frontend build, container build and local smoke test pass.
- [ ] Real least-privilege owner-approved AWS verification documented separately; mock success is not live validation.
- [ ] HTTPS and session privacy checks passed before public use; operate invite-only initially.
- [ ] No real deployment/provisioning from the current task; document exact blockers and unverified steps.

## 10. Resume entry (after corresponding verification)

**CloudOptix — AWS FinOps & Cloud Cost Optimization Platform**  
Python, FastAPI, Boto3, React, AWS IAM/STS, CloudFormation, Docker, GitHub Actions, Linux

- Developed a cross-account AWS cost and inventory platform using short-lived STS credentials, least-privilege IAM and session isolation.
- Implemented Cost Explorer reporting and resource optimization checks with bounded API usage and CSV export.
- Containerized the application and built automated CI checks with a controlled Linux VPS deployment workflow.

Only say “deployed” when deployment is complete. Add real test evidence and measured metrics; never invent cost savings, users or availability.

## 11. Sources and verification boundaries

- Reference repository: https://github.com/pooja-bhavani/finops-bharat
- Inspected source: https://github.com/pooja-bhavani/finops-bharat/blob/master/backend/connect.py
- Scanner: https://github.com/pooja-bhavani/finops-bharat/blob/master/backend/scanner.py
- API: https://github.com/pooja-bhavani/finops-bharat/blob/master/backend/main.py
- Docker: https://github.com/pooja-bhavani/finops-bharat/blob/master/Dockerfile
- Author deployment article: https://medium.com/@poojabhavani19/how-i-automated-finops-bharat-on-aws-elastic-beanstalk-one-sneaky-idle-volume-bf5e07c88429
- AWS IAM best practices: https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html
- AWS external workloads: https://docs.aws.amazon.com/rolesanywhere/latest/userguide/introduction.html
- AWS external IDs: https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-user_externalid.html
- AWS Cost Explorer pricing: https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/
- GitHub licensing guidance: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-a-repository/licensing-a-repository

No reference source was copied, executed, or deployed. Direct full license, all frontend files, and CI workflow contents were not independently inspected. Verify current service permissions and pricing before live testing.
