import unittest

import pandas as pd

from hunter.review import filter_leads


class FilterLeadsTests(unittest.TestCase):
    def setUp(self):
        self.leads = pd.DataFrame([
            {
                "business_name": "HTTPS business",
                "website": "https://example.test",
                "https_status": "HTTPS",
                "mobile_viewport_status": "Present",
                "first_archive_year": 2010,
            },
            {
                "business_name": "HTTP business",
                "website": "http://example.test",
                "https_status": "HTTP",
                "mobile_viewport_status": "Missing",
                "first_archive_year": None,
            },
            {
                "business_name": "No website",
                "website": "",
                "https_status": "Not checked",
                "mobile_viewport_status": "Not checked",
                "first_archive_year": None,
            },
        ])

    def test_filters_can_be_combined(self):
        result = filter_leads(
            self.leads,
            website_presence="Listed",
            https_status="HTTPS",
            mobile_viewport="Present",
            archive_history="Found",
        )

        self.assertEqual(result["business_name"].tolist(), ["HTTPS business"])

    def test_no_archive_filter_keeps_only_rows_without_archive_evidence(self):
        result = filter_leads(self.leads, archive_history="No data")

        self.assertEqual(result["business_name"].tolist(), ["HTTP business", "No website"])

    def test_missing_review_columns_are_treated_as_not_checked(self):
        leads = pd.DataFrame([{"business_name": "Legacy result"}])

        result = filter_leads(leads, https_status="Not checked", mobile_viewport="Not checked")

        self.assertEqual(result["business_name"].tolist(), ["Legacy result"])


if __name__ == "__main__":
    unittest.main()
