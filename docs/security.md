# Security review and threat model

## Controls implemented locally

- [x] Disabled live setup by default; strict role path, commercial partition, pilot allowlist, target identity and exact role trust checks.
- [x] Explicit temporary platform profile file and nonempty session token; configured expiry; no default SDK credential resolution for account data.
- [x] Random session cookie, CSRF and external ID; HTTP-only, SameSite Strict, Secure when configured; rotation on successful connection.
- [x] Exact Origin on mutations, CSRF for existing sessions, no permissive CORS, 4 KiB mutation body limit; security headers and private no-store responses.
- [x] Account/session cache only; TTL purge, disconnect clear and per-call active-session checks; stale work discarded.
- [x] Explicit audit consent, per-account cooldown/hourly limit, CE attempt quota, bounded pages/items/regions/time/concurrency and process RAM capacity.
- [x] CSV formula protection, no customer secrets returned, no browser persistent storage, disabled API access logging, no trace logging of SDK responses.
- [x] No resource write operations, guest key collection, arbitrary outbound URLs, webhook inputs or automated cleanup.

## Threats and residual risks

| Threat | Control / remaining review |
| --- | --- |
| Confused deputy | Random external ID, strict role namespace/account, exact trust template, verified target and exact retrieved role trust; inspect pilot stack before enabling. |
| Session theft | HTTPS, opaque HttpOnly cookie, no-store and CSRF. A stolen valid session cookie is a bearer credential; browser/device security and TLS remain important. Rotation invalidates old IDs. |
| Cross-account leakage | One target per session, no shared tenant cache, guarded export; no caller-provided account/role on audit. |
| Billing abuse | RAM counters reserved before calls, no implicit retries, rolling account/global/IP caps. Restart resets counters; proxy groups callers by peer address in this example, which is conservative. |
| Slow scans | SDK connect/read timeouts, admission deadline, max attempts/pages, concurrent slot ceiling. A request already in flight cannot be recalled; no new request after the next guard observes invalidation. |
| Response size | AWS endpoint-level response limits, page/item caps, result count caps, bounded sessions, container RAM cap. Large upstream pages may transiently consume SDK memory. |
| Credential compromise | No credentials written by application or emitted to client. Operator-owned temporary file must be protected, mounted read-only and removed/rotated externally. |
| Browser private data | HTTP response cache controls; no service worker or storage. Explicitly downloaded template/CSV is controlled by the visitor and contains their role trust external ID/findings respectively. |
| Untrusted inputs | Pydantic validation, fixed operations and region allowlist, no custom endpoints or content reads, CSV escaping. |

## Pending review before public/live use

- [ ] Approve exact test account, profile, temporary expiry, platform role, region(s), allowed API request cost and stack trust/policy.
- [ ] Verify role/organization billing permissions, recorded real call counts, credential identity expiration and disconnect using approved test account.
- [ ] Assess HTTPS, reverse proxy headers, log rotation, host limits, certificate renewal, security headers and invite enrollment.
- [ ] Confirm VPS operator identity refresh mechanism; no persistent keys or automatically provisioned CA.
- [ ] Review actual pilot pricing, data access, privacy notice, incident/credential revocation and rollback.
- [ ] Obtain explicit public onboarding approval after the invite-only pilot.

