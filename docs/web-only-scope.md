# Web-only product scope

The product is the existing Cloudflare web dashboard. Do not develop or package a Windows EXE, desktop application, installer, or desktop UI. Do not access, install software on, or build on the owner's PC.

The Python/Playwright runner is a backend component only. Its standalone CLI is a development/test entry point, not a required end-user installation.

Keep development on feature/autonomous-website-audit. Do not merge or deploy before explicit acceptance and verified tests.

## Remote execution gate
A browser-capable remote execution environment must be identified and verified within the zero-budget constraint. Cloudflare Workers cannot be assumed to run the existing Python/Chromium process. Evaluate browser rendering or a compatible remote runner, including quotas, authentication, isolation, file transfer, and evidence retention. Do not assume free quotas suffice or use GitHub Actions as a required execution path.

## Acceptance
Web dashboard starts and observes an authorized audit, receives actual evidence and results, supports cancellation and recovery, and produces reports. No untested functionality may be marked PASS. No desktop dependency for end users.


## Zero persistent backend storage (mandatory)
Do not persist audit URLs, user inputs, results, screenshots, uploaded or downloaded files, history, or reports on backend databases, KV, R2, Durable Object storage, disk volumes, or external logging/analytics services. Use bounded volatile memory for active sessions and stream evidence to the authorized browser. Browser-side persistence is optional and user-controlled; reports are generated client-side where feasible. Temporary browser download artifacts, if unavoidable, must be isolated and deleted promptly; remote execution providers must be evaluated for retention and logging before acceptance. Do not claim zero provider retention without verification. Disable payload logging and review existing Cloudflare observability and GitHub workflow artifact settings before deployment. Configuration and secrets are not audit data and must remain protected. On disconnect or expiry, release session resources; resume from browser-held checkpoints only, with fresh authorization. No backend history or durable recovery. Do not deploy until these requirements are verified.
