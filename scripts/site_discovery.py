"""Pure URL and sitemap parsing helpers shared by crawler and unit tests."""
from urllib.parse import urlparse


def parse_sitemap_document(xml_text):
    """Return ('index'|'urlset', locs); reject malformed or unexpected XML."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_text)
    kind = root.tag.rsplit("}", 1)[-1].lower()
    if kind not in ("sitemapindex", "urlset"):
        return "unknown", []
    locations = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1].lower() == "loc" and node.text:
            value = node.text.strip()
            if value:
                locations.append(value)
    return ("index" if kind == "sitemapindex" else "urlset"), locations


def same_site_http_url(candidate, root_host):
    try:
        parsed = urlparse(candidate)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        candidate_host = parsed.hostname.lower().rstrip(".")
        root = root_host.lower().rstrip(".")
        return candidate_host == root or candidate_host.removeprefix("www.") == root.removeprefix("www.")
    except Exception:
        return False


def same_origin_http_url(candidate, root_url):
    """Return True only when scheme, hostname and effective port match the entry URL."""
    try:
        target = urlparse(candidate)
        root = urlparse(root_url)
        if target.scheme not in ("http", "https") or root.scheme not in ("http", "https"):
            return False
        if not target.hostname or not root.hostname or target.username or target.password or root.username or root.password:
            return False
        target_port = target.port or (443 if target.scheme == "https" else 80)
        root_port = root.port or (443 if root.scheme == "https" else 80)
        return (target.scheme.lower(), target.hostname.lower().rstrip("."), target_port) == (
            root.scheme.lower(), root.hostname.lower().rstrip("."), root_port
        )
    except Exception:
        return False


AUTO_CLICK_BLOCKLIST = (
    "delete", "remove", "logout", "log out", "sign out", "reset", "clear",
    "pay", "checkout", "submit", "unsubscribe", "buy", "purchase",
    "place order", "order now", "book now", "login", "log in", "sign in",
    "register", "password", "billing", "payment", "transfer", "cancel",
    "confirm", "ok", "yes", "continue", "next", "accept all", "allow all", "agree to all",
)


def is_safe_interactive_label(label, element_type="button", input_type="", in_form=False):
    """Conservative allow check for labeled, non-form UI controls."""
    import re
    if in_form or (element_type == "button" and input_type in ("submit", "reset", "image")):
        return False
    normalized = re.sub(r"\s+", " ", str(label or "").lower()).strip()
    if not normalized:
        return False
    return not any(re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", normalized)
                   for word in AUTO_CLICK_BLOCKLIST)
