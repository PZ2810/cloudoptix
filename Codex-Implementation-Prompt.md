# CloudOptix — master Codex CLI implementation prompt

## How to use
1. Download the three Markdown files and place them in your new cloudoptix repository root.
2. With PowerShell open in the correct folder, run `git init` if the folder is not already a Git repo, then `codex`.
3. Paste the text under START PROMPT as a normal task. If your installed CLI supports a goal feature, you can optionally use that feature to keep the same acceptance criteria; it is not required.
4. Review the plan and local progress; do not supply secrets in chat. Stop before live AWS calls, provisioning, remote access, Git push or deployment. Approve those operations separately later.

---

## START PROMPT

Act as a senior AWS FinOps, full-stack and DevOps engineer. Build an original, resume-ready project named **CloudOptix** entirely in the current repository.

Read AGENTS.md and CloudOptix-Project-Blueprint.md first. Use the reference https://github.com/pooja-bhavani/finops-bharat for functional inspiration only. Its root exposes no verified reuse license; do not clone/copy project files, styling, artwork or text. Create your own implementation and interface, and credit the reference in README. If any detail is ambiguous, follow the blueprint and document the decision. No repeated architecture redesign or new repo.

### Objective
Build a real onboarding workflow where a visitor connects their own AWS account, creates a read-only role with an original CloudFormation template, submits the role ARN, and receives their account-specific FinOps dashboard using temporary STS credentials. A disconnected visitor sees an empty connection screen, not fake billing. Host later on the existing Linux VPS via Docker/Nginx, with GitHub Actions CI and controlled deployment.

### Non-negotiable boundaries
- No provisioning, cloud API calls against real accounts, deploying, SSH, Git push or external publishing in this task. Use mocked AWS SDK tests only. Do not ask for permanent keys.
- No Terraform, persistent DB, managed AWS hosting, paid AI, forced synthetic public demo or automatic remediation.
- No ambient AWS credential fallback. The server principal on a non-AWS VPS must have its own separately approved restricted credential provider. Local tests must work without credentials. Fail closed if configured live access lacks a supported temporary identity.
- Never store customer credentials/results to disk, log sensitive data or return keys in API/JS/cookies.
- Original UI only, with minimal meaningful navigation.

### Execute in phases

**1. Repository and foundations**
- Inspect current directory and existing code; make concise plan in PROGRESS.md. If empty, scaffold React/TypeScript/Vite frontend and Python/FastAPI/Boto3 backend; use lockfiles, .gitignore and .env.example. Respect Windows local development and Linux containers.
- Build an original responsive dashboard shell, connection screen and disconnected/empty/forbidden/expired states. No invented user spend; test fixtures exist only under tests.
- Implement health/status and separation of platform and customer AWS clients with dependency injection. Default LIVE_AWS_ENABLED=false (or equivalent). Tests must prevent outbound calls.

**2. Secure onboarding and sessions**
- Create an original CloudFormation YAML template containing a narrowly scoped customer IAM role, exact approved platform principal and per-connection ExternalId condition, role ARN output and read actions for implemented features only. Verify IAM action names against official docs, scope where supported; no broad wildcards for actions. Treat template rendering and download as local data generation, never call CreateStack.
- Provide manual template-upload console instructions; optional quick-create only with separately approved compatible template hosting and fixed trusted URLs. Explain role deletion and browser-session lifetime.
- Implement connection start, verify, status and disconnect. Use server-generated opaque session ID/external ID, secure HttpOnly SameSite cookie, CSRF/Origin checks, role ARN/account/namespace validation, restricted AssumeRole and GetCallerIdentity verification. Use short-lived assumed-role credentials with single-tenant clients. Rotate session ID after verified onboarding while preserving intended external ID binding. Idle TTL 15 min, absolute TTL 60 min, target STS duration 15 min subject to AWS limits.
- Use a bounded, concurrency-safe single-worker in-memory session manager. No persistent customer results. Purge credentials/results on disconnect or expiry, discard in-flight tasks from expired sessions, no silent re-assume/reconnect. Never rely on browser close to guarantee deletion; document TTL.
- All private routes check active server-side session. Test two concurrent tenants, tampered/missing cookies, wrong ID, incorrect account, stale sessions, logout races, unauthorized exports, no ambient fallback. Private payload no-store; production uses HTTPS; don't enable permissive CORS.

**3. FinOps core**
- Use real Boto3 adapters with mocked tests: Cost Explorer monthly spend grouped by service (up to six months, primary bill view only), correct metric/currency/date range, estimated/partial/empty/error handling and transparent last-updated time. Do not conflate account aggregate cost with resource-level savings. Use Decimal.
- Discover enabled regions and let user select a bounded set. Detect unattached EBS volumes, unassociated Elastic IPs, old owner snapshots, and potentially low-CPU EC2 using sufficient CloudWatch history. Handle pagination, missing metrics, access denied, throttling and partial region errors. Missing data never means idle. Show evidence and review notes; age means creation age unless actual idle duration is known.
- Output actual findings and optional clearly qualified savings estimates only when pricing basis is documented. Avoid double counting. Implement safe CSV export from authorized cached results only; prevent formula injection.
- Implement explicit POST audit after consent; GET pages, dashboard polling/filtering/downloads must consume existing session cache only. No background scans; no vendor endpoint inputs. Bound calls/regions/results/timeouts/concurrency and caches. Initial pilot CE limits: 5 attempted requests/pages per audit, 10 per account per process day, 50 globally per process day; reserve atomically before attempts and prevent hidden SDK retries or count them. Per-account/session cooldown and IP limits. RAM quotas reset on restart; label application limits, not AWS billing caps. Zero AWS calls from disconnected pages. Test quota, cache hits, concurrent attempts and retries.
- Show clean overview, real cost trend, service breakdown, filters, findings table, recommendations, settings and disconnect. Empty when not connected; UI clearly shows stale/incomplete data.

**4. Reference-aligned extensions**
- After core passes, implement read-only existing budget/anomaly visibility where documented and mocked, plus original guide for users to configure AWS alerts manually. Do not create subscriptions/monitors, deliver unsolicited notifications, or implement unsafe webhook inputs.
- Incrementally add broader AWS inventory adapters for common services from the blueprint; each adapter has exact read permissions, bounded pagination and tests. No secret values, function code, object contents or message bodies.
- Add original learn page or short documentation with safe read-only CLI examples; third-party terminal lab, carbon estimates, multi-cloud, automatic alert relay/cleanup are deferred unless separately approved and supported. Report which parts are complete.
- If time is limited, prioritize Release A and security acceptance over breadth. Do not mark partial extensions as done.

**5. DevOps packaging**
- Implement multi-stage Docker build compiling frontend and running backend/static assets with non-root user. Use same-origin and one API worker, dependency versions locked, safe health check, resource limits, no public backend host binding in VPS example. Provide Compose local configuration and Nginx example without touching live host.
- Implement GitHub Actions CI: lint, unit/integration tests, frontend build, container build, optional security checks. Test without AWS credentials, external writes or deployed resources. Pin actions and use minimal workflow permissions.
- Prepare a disabled-by-default/manual approval deployment workflow and VPS runbook with restricted SSH key/account, image/version pinning, health and rollback, TLS, host capacity/ports inspection, secrets management and log rotation. No execution.
- Document VPS platform identity options: local temporary approved CLI credentials; future restricted workload identity using an approved existing external CA/Roles Anywhere or a supervised temporary credential mechanism. Never create paid CA/role or install persistent root keys. If no proper identity, leave public live disabled until resolved.

**6. Verification and delivery**
- Run all relevant local tests and fix actual failures, lint and type checks; build frontend, Docker image and local smoke test if Docker available. Do not pretend CI ran remotely. Record exact commands, outputs, test counts and blockers.
- Create README with installation (Windows and Docker), architecture diagram, connection steps, credit/charges caveats, least privilege, customer role removal, invite-only initial pilot, privacy/TTL, security tests, reference attribution and known limits. Include deployment/runbook and safe interview talking points.
- Update PROGRESS.md with completed and deferred features. Add a resume section only describing verified implementation; "live tested" and "deployed" remain pending until approved and validated. No made-up savings metrics.
- Finish with git diff/status, test evidence and the next approval gate. Do not push, deploy, provision or call live AWS.

### Acceptance
- App builds locally, disconnected visitor causes zero AWS calls, secure connection verified through mocks, two tenants cannot read one another, no default owner AWS fallback.
- Four findings and Cost Explorer view have real adapter implementations with correct mocked responses, partial/error states and no fabricated data; quota and session expiration tests pass.
- Docker and CI files valid; docs and security review checklist complete. Any external blocker flagged, never faked.
- Stop at local development complete. Ask for approval before actual AWS test-account/role setup and deployment.

Work autonomously through local implementation, testing and documentation. Pause only for a genuine external blocker or a requested action beyond scope. Explain each major AWS integration decision in simple terms so I can defend it in an interview.

## END PROMPT
