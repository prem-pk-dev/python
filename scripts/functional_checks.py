"""Read-only browser assertions; a click alone never proves functionality."""
from urllib.parse import urlsplit

async def verify(page, expectation):
    """Evaluate an explicitly supplied expected outcome on the current page."""
    kind = expectation.get("kind")
    value = expectation.get("value")
    if kind not in {"visible", "hidden", "text", "url_path"}:
        return {"status": "NOT_TESTED", "reason": "Unsupported expectation"}
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        return {"status": "NOT_TESTED", "reason": "Invalid expected value"}
    try:
        if kind == "url_path":
            actual = urlsplit(page.url).path
            passed = actual == value
        else:
            selector = expectation.get("selector")
            if not isinstance(selector, str) or not selector.strip() or len(selector) > 500:
                return {"status": "NOT_TESTED", "reason": "Explicit selector required"}
            locator = page.locator(selector)
            if kind == "visible":
                await locator.wait_for(state="visible", timeout=5000)
                actual = "visible"
                passed = True
            elif kind == "hidden":
                await locator.wait_for(state="hidden", timeout=5000)
                actual = "hidden or absent"
                passed = True
            else:
                actual = await locator.inner_text(timeout=5000)
                passed = value in actual
        return {"status": "PASS" if passed else "FAIL", "kind": kind,
                "expected": value, "actual": actual[:500]}
    except Exception as exc:
        from playwright.async_api import TimeoutError
        return {"status": "FAIL" if isinstance(exc, TimeoutError) else "BLOCKED",
                "kind": kind, "expected": value, "reason": str(exc)[:300]}
