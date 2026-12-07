"""Small dependency-free helpers for visual crawler audit reporting."""


def audit_ui_status(checks, device):
    """Return the screenshot QA status using the full audit snapshot."""
    metrics = checks.get("viewport_checks", {}).get(device, {})
    layout = checks.get("layout_warnings", {})
    clean = (
        checks.get("http_ok", False)
        and not metrics.get("horizontal_overflow", False)
        and not metrics.get("broken_images", 0)
        and not checks.get("console_error_count", 0)
        and not checks.get("page_error_count", 0)
        and not checks.get("failed_network_response_count", 0)
        and not layout.get("clipped_count", 0)
        and not layout.get("overlapping_count", 0)
    )
    return "pass" if clean else "warning"
