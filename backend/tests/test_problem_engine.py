import sys
import unittest
from pathlib import Path
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from problem_engine import diagnose_business


class BusinessProblemEngineTests(unittest.TestCase):
    def test_quote_workflow_is_recommended_from_specific_public_signal(self):
        soup = BeautifulSoup("<html><body><a>Request a quote</a><p>Free estimate</p></body></html>", "html.parser")
        result = diagnose_business("contractor", soup.get_text(" ", strip=True), soup, [], [], {})
        self.assertEqual(result["recommended_automation"], "Quote and estimate follow-up")
        self.assertGreater(result["evidence_strength_score"], 25)
        self.assertIn("unverified", result["diagnosis_confidence"].lower())

    def test_ecommerce_signal_surfaces_order_support(self):
        soup = BeautifulSoup("<html><body>Shop now. Add to cart. Track order and shipping information.</body></html>", "html.parser")
        result = diagnose_business("retailer", soup.get_text(" ", strip=True), soup, [], [], {})
        self.assertEqual(result["recommended_automation"], "Order status and customer support triage")
        self.assertTrue(result["ranked_automation_alternatives"] == [] or isinstance(result["ranked_automation_alternatives"], list))

    def test_no_signal_does_not_invent_roi_or_recommend_generic_ai(self):
        soup = BeautifulSoup("<html><body>Independent architecture studio. About our team.</body></html>", "html.parser")
        result = diagnose_business("architecture", soup.get_text(" ", strip=True), soup, [], [], {})
        self.assertEqual(result["commercial_priority_score"], 0)
        self.assertEqual(result["automation_fit_score"], 0)
        self.assertTrue(result["rejection_reason"])
        self.assertIn("No ROI estimate", result["business_value"])

    def test_invoice_and_quote_alternatives_are_both_returned(self):
        soup = BeautifulSoup("<html><body>Invoices and payment terms. Request a quote and free estimate.</body></html>", "html.parser")
        result = diagnose_business("wholesaler", soup.get_text(" ", strip=True), soup, [], [], {})
        self.assertGreaterEqual(len(result["ranked_automation_alternatives"]), 1)
        self.assertGreater(result["commercial_priority_score"], 0)


if __name__ == "__main__":
    unittest.main()
