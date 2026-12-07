import unittest

from scripts.site_discovery import (parse_sitemap_document, same_site_http_url,
                                    same_origin_http_url, is_safe_interactive_label)
from scripts.visual_crawler import audit_ui_status


class SitemapDiscoveryTests(unittest.TestCase):
    def test_parse_namespaced_urlset(self):
        xml = """<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.com/a</loc></url><url><loc>https://example.com/b</loc></url></urlset>"""
        kind, urls = parse_sitemap_document(xml)
        self.assertEqual(kind, "urlset")
        self.assertEqual(urls, ["https://example.com/a", "https://example.com/b"])

    def test_parse_sitemap_index(self):
        xml = """<sitemapindex><sitemap><loc>https://example.com/sitemap-products.xml</loc></sitemap></sitemapindex>"""
        kind, urls = parse_sitemap_document(xml)
        self.assertEqual(kind, "index")
        self.assertEqual(urls, ["https://example.com/sitemap-products.xml"])

    def test_reject_unknown_and_malformed_documents(self):
        self.assertEqual(parse_sitemap_document("<feed><entry/></feed>"), ("unknown", []))
        with self.assertRaises(Exception):
            parse_sitemap_document("<urlset>")

    def test_same_origin_is_stricter_than_same_site(self):
        self.assertTrue(same_origin_http_url("https://example.com/a", "https://example.com/"))
        self.assertTrue(same_origin_http_url("https://example.com:443/a", "https://example.com/"))
        self.assertFalse(same_origin_http_url("https://www.example.com/a", "https://example.com/"))
        self.assertFalse(same_origin_http_url("http://example.com/a", "https://example.com/"))
        self.assertFalse(same_origin_http_url("https://example.com:8443/a", "https://example.com/"))
        self.assertFalse(same_origin_http_url("https://other.example.com/a", "https://example.com/"))
        self.assertFalse(same_origin_http_url("javascript:alert(1)", "https://example.com/"))
        self.assertFalse(same_origin_http_url("https://user@example.com/a", "https://example.com/"))

    def test_safe_auto_click_filter(self):
        self.assertTrue(is_safe_interactive_label("Open navigation menu", "button"))
        self.assertTrue(is_safe_interactive_label("Overview", "div"))
        for label in ("Delete account", "Remove user", "Log out", "Reset settings",
                      "Clear data", "Pay now", "Checkout", "Submit", "Unsubscribe",
                      "Sign in", "Confirm purchase", "Accept all cookies"):
            self.assertFalse(is_safe_interactive_label(label))
        self.assertFalse(is_safe_interactive_label("Continue", "button", "submit"))
        self.assertFalse(is_safe_interactive_label("Toggle", "button", "", True))

    def test_full_audit_controls_screenshot_status(self):
        clean = {
            "http_ok": True,
            "viewport_checks": {"Desktop": {"horizontal_overflow": False, "broken_images": 0}},
            "console_error_count": 0, "page_error_count": 0,
            "failed_network_response_count": 0,
            "layout_warnings": {"clipped_count": 0, "overlapping_count": 0},
        }
        self.assertEqual(audit_ui_status(clean, "Desktop"), "pass")
        for key, value in (
            ("http_ok", False), ("console_error_count", 1),
            ("page_error_count", 1), ("failed_network_response_count", 1),
        ):
            changed = {**clean, key: value}
            self.assertEqual(audit_ui_status(changed, "Desktop"), "warning")
        for key, value in (("horizontal_overflow", True), ("broken_images", 1)):
            changed = {**clean, "viewport_checks": {"Desktop": {**clean["viewport_checks"]["Desktop"], key: value}}}
            self.assertEqual(audit_ui_status(changed, "Desktop"), "warning")
        for key in ("clipped_count", "overlapping_count"):
            changed = {**clean, "layout_warnings": {**clean["layout_warnings"], key: 1}}
            self.assertEqual(audit_ui_status(changed, "Desktop"), "warning")

    def test_same_host_only(self):
        self.assertTrue(same_site_http_url("https://example.com/a", "example.com"))
        self.assertTrue(same_site_http_url("https://www.example.com/a", "example.com"))
        self.assertTrue(same_site_http_url("https://example.com/a", "www.example.com"))
        self.assertFalse(same_site_http_url("https://other.example.com/a", "example.com"))
        self.assertFalse(same_site_http_url("javascript:alert(1)", "example.com"))


if __name__ == "__main__":
    unittest.main()
