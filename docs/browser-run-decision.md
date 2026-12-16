# Remote browser decision

Candidate: Cloudflare Browser Run browser sessions with Workers binding and JavaScript Playwright adapter. No local PC or GitHub Actions required for this candidate. Free plan documented limits as of 2026-12-16: 10 browser minutes/day, 3 concurrent browsers, one new browser per 20 seconds. https://developers.cloudflare.com/browser-run/limits/

Privacy blocker: provider dashboard exposes run target URLs, status and duration (https://developers.cloudflare.com/changelog/post/2026-04-15-br-rename/). Disabling Worker observability does not establish zero provider retention. Do not enable or deploy this candidate until provider metadata retention and controls are verified against owner requirements. No session recordings, durable crawl jobs or persistent checkpoints. Browser-owned checkpoints only. No paid fallback. If strict zero backend retention includes provider operational metadata, this candidate is not approved absent proof of a suitable control.

Implementation direction: bounded per-page browser sessions or reusable isolated session, explicit authorization, public network egress protection, finally-close, browser-side evidence and resume, quota exhaustion reported as incomplete. Existing Python engine requires a JS adapter or compatible remote host; no claim of feature parity until tests. No production changes.
