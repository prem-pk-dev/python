# Web-only product scope

The product is the existing Cloudflare web dashboard. Do not develop or package a Windows EXE, desktop application, installer, or desktop UI. Do not access, install software on, or build on the owner's PC.

The Python/Playwright runner is a backend component only. Its standalone CLI is a development/test entry point, not a required end-user installation.

Keep development on feature/autonomous-website-audit. Do not merge or deploy before explicit acceptance and verified tests.

## Remote execution gate
A browser-capable remote execution environment must be identified and verified within the zero-budget constraint. Cloudflare Workers cannot be assumed to run the existing Python/Chromium process. Evaluate browser rendering or a compatible remote runner, including quotas, authentication, isolation, file transfer, and evidence retention. Do not assume free quotas suffice or use GitHub Actions as a required execution path.

## Acceptance
Web dashboard starts and observes an authorized audit, receives actual evidence and results, supports cancellation and recovery, and produces reports. No untested functionality may be marked PASS. No desktop dependency for end users.
