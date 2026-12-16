# Autonomous audit upgrade

## Baseline
Existing visual crawler uses Python Playwright, httpx and Pillow, with a Cloudflare Durable Object session hub and a manually dispatched GitHub Actions workflow. Preserve all existing functionality.

## Constraints
No access, installation or build on owner's PC. No production deployment or main changes until acceptance. No paid API or mandatory GitHub Actions for new audit mode. Test authorized public targets only; never bypass authentication, CAPTCHA or access restrictions. No destructive actions. Do not inspect target source repositories.

## Implementation gates
1. Add standalone runner and isolated report output, preserving existing crawler protocol.
2. Add bounded discovery, safe interaction, per-device evidence, and explicit PASS/FAIL/BLOCKED/NOT_TESTED statuses.
3. Add opt-in tool-specific file fixtures and output validators; do not infer success from clicks.
4. Add checkpointing, retry limits, cancellation and recovery.
5. Integrate authenticated runner registration and job control into dashboard without exposing secrets or local filesystem.
6. Add optional local AI with deterministic fallback; never allow model output to bypass safety policy.
7. Generate PDF and machine-readable reports.
8. Run unit, integration, browser fixture, security and regression tests in an isolated environment. Verify deployment triggers before merge. Do not merge if required checks cannot run.

## Open constraint
A free, internet-enabled execution host must be available for real browser testing. The owner's PC is not authorized for development/build. A cloud dashboard alone does not provide a free unlimited Chromium runtime.
