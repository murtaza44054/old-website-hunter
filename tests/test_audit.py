import unittest
from unittest.mock import Mock, patch

import requests

from hunter.audit import _domain_created, _homepage_review_signals, _wayback, audit_website


class HomepageReviewSignalTests(unittest.TestCase):
    def test_extracts_observable_homepage_signals(self):
        signals = _homepage_review_signals(
            '<html><head><title> Example Business </title>'
            '<meta content="width=device-width, initial-scale=1" name="viewport"></head></html>',
            "https://example.test/",
            200,
        )

        self.assertEqual(signals, {
            "https_status": "HTTPS",
            "mobile_viewport_status": "Present",
            "page_title_status": "Present",
        })

    def test_missing_metadata_is_reported_as_missing_only_when_html_was_checked(self):
        signals = _homepage_review_signals(
            "<html><head><title> </title></head><body></body></html>",
            "http://example.test/",
            200,
        )

        self.assertEqual(signals, {
            "https_status": "HTTP",
            "mobile_viewport_status": "Missing",
            "page_title_status": "Missing",
        })

    def test_unavailable_homepage_is_not_mislabeled_as_missing_metadata(self):
        signals = _homepage_review_signals("", "https://example.test/", None)

        self.assertEqual(signals, {
            "https_status": "Unavailable",
            "mobile_viewport_status": "Not checked",
            "page_title_status": "Not checked",
        })

    def test_business_without_website_has_explicit_not_checked_signals(self):
        result = audit_website("")

        self.assertEqual(result["age_signal"], "No website listed")
        self.assertEqual(result["https_status"], "Not checked")
        self.assertEqual(result["mobile_viewport_status"], "Not checked")
        self.assertEqual(result["page_title_status"], "Not checked")
        self.assertEqual(result["rdap_status"], "Not checked")
        self.assertEqual(result["wayback_status"], "Not checked")

    @patch("hunter.audit.requests.get")
    def test_rdap_distinguishes_missing_date_from_unavailable_service(self, get):
        response = Mock(ok=True, status_code=200)
        response.json.return_value = {"events": []}
        get.return_value = response
        self.assertEqual(_domain_created("example.test"), ("", "No registration date reported"))

        get.side_effect = requests.ConnectionError("service unavailable")
        self.assertEqual(_domain_created("example.test"), ("", "Unavailable"))

    @patch("hunter.audit.requests.get")
    def test_wayback_distinguishes_no_snapshots_from_unavailable_service(self, get):
        response = Mock(ok=True)
        response.json.return_value = [["timestamp", "original", "statuscode"]]
        get.return_value = response
        self.assertEqual(_wayback("example.test"), (None, None, 0, "", "No snapshots found"))

        get.side_effect = requests.ConnectionError("service unavailable")
        self.assertEqual(_wayback("example.test"), (None, None, 0, "", "Unavailable"))


if __name__ == "__main__":
    unittest.main()
