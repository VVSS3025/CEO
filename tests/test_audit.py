import contextlib
import io
import json
import unittest
from unittest.mock import patch
from sitecheck_seo.audit import audit_html, audit_url
from sitecheck_seo.cli import main

URL = "https://example.test/"
GOOD = """<html lang="en"><head><title>Example page</title>
<meta name="description" content="A useful example.">
<meta name="viewport" content="width=device-width">
<link rel="canonical" href="/"></head><body><h1>Example</h1>
<img src="decorative.png" alt=""></body></html>"""

class AuditTests(unittest.TestCase):
    def codes(self, html, **kwargs):
        return {f["code"] for f in audit_html(html, URL, **kwargs)["findings"]}

    def test_good_page(self):
        self.assertEqual(self.codes(GOOD), set())

    def test_missing_metadata(self):
        self.assertTrue({"title_missing", "description_missing", "h1_missing", "alt_missing",
                         "lang_missing", "viewport_missing"}.issubset(self.codes("<img src='x'>")))

    def test_empty_alt_is_allowed(self):
        self.assertNotIn("alt_missing", self.codes("<img alt=''>"))

    def test_noindex(self):
        self.assertIn("noindex", self.codes(GOOD, robots_header="googlebot: noindex"))
        self.assertIn("noindex", self.codes('<meta name="robots" content="none">'))

    def test_canonical(self):
        self.assertIn("canonical_other", self.codes('<link rel="canonical" href="/other">'))
        self.assertIn("canonical_empty", self.codes('<link rel="canonical" href="">'))
        self.assertIn("canonical_multiple", self.codes(GOOD + '<link rel="canonical" href="/">'))

    def test_http_error(self):
        self.assertIn("http_error", self.codes(GOOD, status=404))

    def test_truncation(self):
        self.assertIn("body_truncated", self.codes(GOOD, truncated=True))

    def test_url_validation(self):
        for url in ["file:///etc/passwd", "https://user:pass@example.com", "example.com"]:
            with self.assertRaises(ValueError):
                audit_url(url)

    @patch("sitecheck_seo.cli.audit_url")
    def test_cli_json_strict(self, mock):
        mock.return_value = audit_html("<html></html>", URL)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([URL, "--json", "--strict"]), 1)
        self.assertEqual(json.loads(out.getvalue())[0]["url"], URL)

    @patch("sitecheck_seo.cli.audit_url", side_effect=ValueError("test error"))
    def test_cli_failed_request(self, mock):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([URL]), 1)

if __name__ == "__main__":
    unittest.main()
