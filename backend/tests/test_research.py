import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main


class ResearchQualityTests(unittest.TestCase):
    def test_restaurant_synonyms_match(self):
        matched, hits = main.niche_evidence("restaurants", "A family-owned cafe and bistro serving dinner")
        self.assertTrue(matched)
        self.assertTrue(hits)

    def test_unrelated_business_does_not_match_restaurant_niche(self):
        matched, _ = main.niche_evidence("restaurants", "Professional plumbing and drain repair services")
        self.assertFalse(matched)

    def test_search_combines_google_and_bing_candidates(self):
        class Response:
            status_code = 200
            headers = {"content-type": "text/html"}
            def __init__(self, text):
                self.text = text

        pages = [
            Response('<div class="MjjYud"><a href="https://cafe-one.example/"><h3>Cafe One</h3></a></div>'),
            Response('<li class="b_algo"><h2><a href="https://bistro-two.example/">Bistro Two</a></h2></li>'),
        ]
        with patch.object(main.requests, "get", side_effect=pages):
            found = main.search_web("restaurants in London", limit=5)
        self.assertEqual({item["url"] for item in found}, {
            "https://cafe-one.example/", "https://bistro-two.example/"
        })

    def test_directory_results_are_rejected(self):
        candidate = {
            "name": "The Best Restaurants in Town - Directory",
            "url": "https://directory.example.org/restaurants",
            "snippet": "Restaurants and dining guide",
        }
        with patch.object(main, "get", return_value="<html><title>Restaurant directory</title><body>Restaurants</body></html>"):
            self.assertIsNone(main.inspect_site(candidate, "Video Editing", "restaurants"))

    def test_unrelated_site_is_rejected(self):
        candidate = {
            "name": "Local Plumbing",
            "url": "https://plumbing.example.org/",
            "snippet": "Plumbing services",
        }
        html = "<html><head><title>Plumbing repair</title></head><body>Plumbing and drain services</body></html>"
        with patch.object(main, "get", return_value=html):
            self.assertIsNone(main.inspect_site(candidate, "Video Editing", "restaurants"))

    def test_missing_social_links_do_not_create_positive_score_bonus(self):
        candidate = {
            "name": "Cafe Home",
            "url": "https://cafe.test/",
            "snippet": "Cafe and restaurant",
        }
        html = "<html><head><title>Corner Cafe</title></head><body>Independent cafe serving breakfast and lunch.</body></html>"
        with patch.object(main, "get", return_value=html):
            lead = main.inspect_site(candidate, "Video Editing", "restaurants")
        self.assertIsNotNone(lead)
        self.assertEqual(lead["score"], 50)
        self.assertTrue(any("does not confirm" not in item.lower() for item in lead["evidence"]))


if __name__ == "__main__":
    unittest.main()
