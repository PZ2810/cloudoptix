# Future VPS deployment and rollback

This is a local preparation runbook. Host actions require separate owner approval.

## Approval gates

1. Approve the exact test account(s), intended role ARN/principal, temporary identity and expiration, region(s) and estimated API charges. Review the customer-role template manually. Validate against mocks first, then perform a controlled approved test.
2. Owner provides VPS hostname/domain, restricted deploy user and authorized SSH method. Inspect capacity and existing services with read-only commands such as `df -h`, `free -h`, `ss -lntp`, `docker ps`, and `nginx -T` only after access approval. Record existing ports, storage, RAM, current Nginx routes and rollback plan.
3. Agree on exact reviewed image digest, TLS certificate/domain, loopback port, supervisor and manifest. Configure GitHub protected environment reviewers. Deployment workflow is disabled unless repository variable CLOUDOPTIX_DEPLOY_ENABLED is true; it validates the version and serves as a review gate for the separately approved manual host operations.

## Identity

For a supervised pilot use an independently approved temporary role profile outside the repo with file permission restricted to the service UID. Mount the file read-only inside the container at an operator-chosen path. Set PLATFORM_CREDENTIALS_FILE, PLATFORM_PROFILE, PLATFORM_EXPIRES_AT (timezone-aware ISO UTC), PLATFORM_PRINCIPAL_ARN and PILOT_ACCOUNTS. The backend requires HTTPS origin, Secure cookie and LIVE_AWS_ENABLED=true. Inspect identity and expiry before enabling. No automatic refresh; restart/reconnect after operator credential rotation.

Future workload identity may use AWS IAM Roles Anywhere with an already trusted external CA and separately reviewed credentials broker. Evaluate setup, cost, permissions and rotation first. Do not assume an EC2 instance profile on a VPS. Keep all live access disabled if no approved temporary identity exists.

## Procedure after approval

Build/test the image in CI, pin the image by immutable digest from an approved registry, and retain the previous image and configuration. Copy the Compose example into the reviewed target and adjust image reference, loopback binding and environment. Do not mount the Docker socket; keep non-root, read-only filesystem and caps. Restrict deployment access to the specific service user/controlled commands. Avoid broad sudo or sharing SSH credentials.

Install a reviewed Nginx server block based on infra/nginx.conf.example. Validate with `nginx -t`, issue/renew TLS using the host's approved certificate mechanism, and reload only after confirming existing services are preserved. Route HTTPS to the loopback container, verify GET health, static UI, no-store and secure-cookie headers, and check the application remains disconnected by default. Enable live only for reviewed pilot account(s). Monitor health, RAM, container restarts, and bounded log rotation without recording account data/credentials.

## Rollback

Disable live onboarding first. Stop the new container and replace it with the previously reviewed digest/configuration. Restart the previous service, validate health and static UI, restore previous Nginx config if needed, run nginx -t and reload. Inform pilot visitors that sessions and quota state are lost when restarting and that they should remove their roles/reconnect if appropriate. Revoke compromised credentials via separately authorized AWS operator actions. Preserve evidence limited to non-sensitive test outcomes and health status.

