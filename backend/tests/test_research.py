import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main


class ResearchQualityTests(unittest.TestCase):
    def test_indian_dentist_search_targets_local_clinic_directories(self):
        body = main.ResearchRequest(
            niche="dentists", location="India",
            service="Graphic Design", quantity=5
        )
        queries = main.build_search_queries(body)
        self.assertEqual(len(queries), 3)
        self.assertIn("site:practo.com", queries[0])
        self.assertIn("site:justdial.com", queries[1])
        self.assertIn("site:sulekha.com", queries[2])

    def test_broad_country_search_expands_to_real_business_cities(self):
        body = main.ResearchRequest(
            niche="restaurants", location="United States",
            service="Video Editing", quantity=5
        )
        queries = main.build_search_queries(body)
        self.assertEqual(len(queries), 3)
        self.assertTrue(any("New York City" in query for query in queries))
        self.assertTrue(any("Los Angeles" in query for query in queries))
        self.assertTrue(any("Chicago" in query for query in queries))
        self.assertTrue(all('"United States"' in query for query in queries))
        self.assertTrue(all("official website" in query for query in queries))

    def test_extended_freelance_services_add_relevant_search_terms(self):
        cases = {
            "Animation": "motion graphics",
            "Copywriting": "content writing",
            "UI/UX Design": "user experience",
            "Email Marketing": "newsletter",
            "Paid Advertising": "campaign",
            "Virtual Assistance": "customer support",
            "Photography": "photo gallery",
            "Translation": "multilingual",
            "Data Entry": "inventory",
        }
        for service, expected in cases.items():
            with self.subTest(service=service):
                body = main.ResearchRequest(
                    niche="restaurants", location="London",
                    service=service, quantity=5
                )
                self.assertTrue(any(expected in query for query in main.build_search_queries(body)))

    def test_india_queries_include_country_and_expand_healthcare_directories(self):
        body = main.ResearchRequest(
            niche="dentists", location="India",
            service="Graphic Design", quantity=5
        )
        queries = main.build_search_queries(body)
        self.assertTrue(all('"India"' in query for query in queries))
        self.assertTrue(all("branding" not in query for query in queries))
        for domain in ("webmd.com", "zocdoc.com", "healthgrades.com", "opencare.com"):
            self.assertTrue(main.is_directory_candidate({
                "name": "Dentists", "url": "https://www." + domain + "/dentists", "snippet": ""
            }))

    def test_restaurant_synonyms_match(self):
        matched, hits = main.niche_evidence("restaurants", "A family-owned cafe and bistro serving dinner")
        self.assertTrue(matched)
        self.assertTrue(hits)

    def test_unrelated_business_does_not_match_restaurant_niche(self):
        matched, _ = main.niche_evidence("restaurants", "Professional plumbing and drain repair services")
        self.assertFalse(matched)

    def test_search_uses_public_bing_rss_feed(self):
        class Response:
            status_code = 200
            headers = {"content-type": "application/rss+xml"}
            text = """<rss><channel>
                <item><title>Cafe One</title><link>https://cafe-one.example/</link><description>Cafe</description></item>
                <item><title>Bistro Two</title><link>https://bistro-two.example/</link><description>Bistro</description></item>
            </channel></rss>"""

        with patch.object(main.requests, "get", return_value=Response()):
            found = main.search_web("restaurants in London", limit=2)
        self.assertEqual({item["url"] for item in found}, {
            "https://cafe-one.example/", "https://bistro-two.example/"
        })

    def test_search_filters_unrelated_rss_results_by_requested_niche(self):
        class Response:
            status_code = 200
            headers = {"content-type": "application/rss+xml"}
            text = """<rss><channel>
                <item><title>Cafe One</title><link>https://cafe-one.example/</link><description>Independent cafe</description></item>
                <item><title>Sunrise Today</title><link>https://sunrisetoday.example/</link><description>Sunrise and sunset calculator</description></item>
            </channel></rss>"""

        with patch.object(main.requests, "get", return_value=Response()):
            found = main.search_web("restaurants in India", limit=2, market="IN", niche="restaurants")
        self.assertEqual([item["url"] for item in found], ["https://cafe-one.example/"])

    def test_search_keeps_known_directory_pages_for_business_expansion(self):
        class Response:
            status_code = 200
            headers = {"content-type": "application/rss+xml"}
            text = """<rss><channel>
                <item><title>The 38 Best Restaurants in Chicago</title><link>https://www.eater.com/maps/chicago-restaurants</link></item>
            </channel></rss>"""

        with patch.object(main.requests, "get", return_value=Response()):
            found = main.search_web("restaurants in Chicago", limit=2)
        self.assertTrue(any(item["url"] == "https://www.eater.com/maps/chicago-restaurants" for item in found))

    def test_search_skips_listicles_and_keeps_individual_business_sites(self):
        class Response:
            status_code = 200
            headers = {"content-type": "application/rss+xml"}
            text = """<rss><channel>
                <item><title>The 38 Best Restaurants in Chicago</title><link>https://eater.example/maps/best</link></item>
                <item><title>Best Restaurants Near Me</title><link>https://guide.example/restaurants</link></item>
                <item><title>Cafe North</title><link>https://cafe-north.example/</link></item>
                <item><title>Bistro West</title><link>https://bistro-west.example/</link></item>
            </channel></rss>"""

        with patch.object(main.requests, "get", return_value=Response()):
            found = main.search_web("restaurants in Chicago", limit=2)
        self.assertEqual({item["url"] for item in found}, {
            "https://cafe-north.example/", "https://bistro-west.example/"
        })

    def test_diagnostics_returns_raw_search_candidates(self):
        class Response:
            status_code = 200
            content = b"html"
            def __init__(self, text, content_type="text/html"):
                self.text = text
                self.headers = {"content-type": content_type}

        pages = [
            Response("""<rss><channel><item><title>Cafe RSS</title><link>https://cafe-rss.example/</link></item></channel></rss>""", "application/rss+xml"),
            Response('<title>Brave</title><a data-testid="result-title" href="https://brave-cafe.example/">Brave Cafe</a>'),
            Response('<title>Bing</title><li class="b_algo"><h2><a href="https://bistro-two.example/">Bistro Two</a></h2></li>'),
        ]
        with patch.object(main.requests, "get", side_effect=pages + [pages[1]] * 4):
            data = main.diagnostics_search(q="restaurants in London", limit=5)
        self.assertEqual(data["count"], 3)
        self.assertEqual(len(data["provider_checks"]), 7)
        self.assertEqual({x["url"] for x in data["results"]}, {
            "https://cafe-rss.example/", "https://brave-cafe.example/", "https://bistro-two.example/"
        })

    def test_directory_discovery_extracts_official_business_sites(self):
        source = {
            "name": "The 38 Best Restaurants in Chicago",
            "url": "https://www.eater.com/maps/chicago-restaurants",
            "snippet": "Restaurant guide",
        }
        page = """<html><body>
          <article><h2>Cafe North</h2><a href="https://cafe-north.example/">Website</a><p>Independent cafe</p></article>
          <article><h2>Bistro West</h2><a href="https://bistro-west.example/">Official Website</a><p>Local bistro</p></article>
          <a href="https://instagram.com/cafenorth">Instagram</a>
        </body></html>"""
        with patch.object(main, "get", return_value=page):
            found = main.expand_directory_page(source, "restaurants")
        self.assertEqual({item["url"] for item in found}, {
            "https://cafe-north.example/", "https://bistro-west.example/"
        })
        self.assertTrue(all(item["name"] in {"Cafe North", "Bistro West"} for item in found))

    def test_directory_results_are_rejected(self):
        candidate = {
            "name": "The Best Restaurants in Town - Directory",
            "url": "https://directory.example.org/restaurants",
            "snippet": "Restaurants and dining guide",
        }
        with patch.object(main, "get", return_value="<html><title>Restaurant directory</title><body>Restaurants</body></html>"):
            self.assertIsNone(main.inspect_site(candidate, "Video Editing", "restaurants"))

    def test_search_market_uses_requested_country(self):
        self.assertEqual(main.search_market_for_location("India"), "IN")
        self.assertEqual(main.search_market_for_location("Lucknow, India"), "IN")
        self.assertEqual(main.search_market_for_location("London, UK"), "GB")
        self.assertEqual(main.search_market_for_location("United States"), "US")

        class Response:
            status_code = 200
            headers = {"content-type": "application/rss+xml"}
            text = """<rss><channel>
                <item><title>Example Dental Clinic</title><link>https://clinic.example/</link></item>
            </channel></rss>"""

        requested_urls = []
        def fake_get(url, **kwargs):
            requested_urls.append(url)
            return Response()

        with patch.object(main.requests, "get", side_effect=fake_get):
            main.search_web("dentists in India", limit=2, market="IN")
        self.assertTrue(any("cc=IN" in url and "mkt=en-IN" in url and "setlang=en" in url for url in requested_urls))

    def test_candidate_filter_rejects_search_noise_before_inspection(self):
        self.assertTrue(main.candidate_matches_niche("dentists", {
            "name": "Smile Dental Clinic", "snippet": "Family dentistry in Delhi",
            "url": "https://smiledental.example/",
        }))
        self.assertFalse(main.candidate_matches_niche("dentists", {
            "name": "Sunrise and Sunset Times", "snippet": "Daily sun times in India",
            "url": "https://sunrise.example/",
        }))
        self.assertTrue(main.candidate_matches_niche("restaurants", {
            "name": "Domino's Pizza", "snippet": "Pizza takeaway",
            "url": "https://www.dominos.co.in/",
        }))

    def test_location_evidence_handles_country_and_city_aliases(self):
        self.assertTrue(main.location_evidence("United States", "Independent restaurant in Seattle, Washington")[0])
        self.assertTrue(main.location_evidence("India", "Restaurant in Lucknow, Uttar Pradesh")[0])
        self.assertFalse(main.location_evidence("India", "Restaurant in Seattle, Washington")[0])
        self.assertTrue(main.location_evidence("New York City, NY, USA", "Located in NYC")[0])
        self.assertFalse(main.location_evidence("London, UK", "Located in Manchester")[0])
        self.assertTrue(main.location_evidence("India", "Pizza restaurant", "https://lapinozpizza.in")[0])

    def test_business_email_validation_rejects_invalid_tlds_and_job_mailboxes(self):
        self.assertTrue(main.is_valid_business_email("contact@offalleyseattle.com"))
        self.assertTrue(main.is_valid_business_email("hello@studio.design"))
        self.assertFalse(main.is_valid_business_email("nIG@tomo.seattle"))
        self.assertFalse(main.is_valid_business_email("jobs@tomo.com"))
        self.assertFalse(main.is_valid_business_email("press@tomo.com"))
        self.assertFalse(main.is_valid_business_email("ufe0einfo@tomo.com"))
        self.assertFalse(main.is_valid_business_email("example@mysite.com"))

    def test_restaurant_email_prefers_same_domain_contact(self):
        candidate = {
            "name": "La Pinoz Pizza",
            "url": "https://lapinozpizza.in",
            "snippet": "Pizza restaurant in India",
        }
        html = """<html><head><title>La Pinoz Pizza</title></head><body>
        Pizza restaurant and takeaway.
        <a href="mailto:copenhagenhospitalityandretail@yahoo.com">Corporate</a>
        <a href="mailto:info@lapinozpizza.in">Contact</a>
        </body></html>"""
        with patch.object(main, "get", return_value=html):
            lead = main.inspect_site(candidate, "Graphic Design", "restaurants", None, "India")
        self.assertIsNotNone(lead)
        self.assertEqual(lead["email"], "info@lapinozpizza.in")

    def test_publisher_domains_are_not_returned_as_business_leads(self):
        candidate = {
            "name": "Off Alley restaurant review",
            "url": "https://www.seattletimes.com/life/food-drink/restaurant-review/",
            "snippet": "Restaurant review and dining guide",
        }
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

    def test_research_deduplicates_domains_and_sorts_ranked_leads(self):
        candidates = [
            {"name": "Cafe One", "url": "https://cafe-one.example/", "snippet": "Cafe"},
            {"name": "Cafe One Contact", "url": "https://cafe-one.example/contact", "snippet": "Contact"},
            {"name": "Bistro Two", "url": "https://bistro-two.example/", "snippet": "Bistro"},
        ]
        leads = [
            {"name": "Cafe One", "domain": "cafe-one.example", "email": "", "score": 55},
            {"name": "Bistro Two", "domain": "bistro-two.example", "email": "hello@bistro-two.test", "score": 70},
        ]
        with patch.object(main, "search_web", return_value=candidates), \
             patch.object(main, "inspect_site", side_effect=leads), \
             patch.object(main.time, "sleep"):
            result = main.research(main.ResearchRequest(
                niche="restaurants", location="London", service="Video Editing", quantity=5
            ))
        self.assertEqual(result["searched"], 2)
        self.assertEqual(result["inspected"], 2)
        self.assertEqual(result["results"][0]["domain"], "bistro-two.example")

    def test_research_reports_unavailable_public_search(self):
        from fastapi import HTTPException
        with patch.object(main, "search_web", return_value=[]), patch.object(main.time, "sleep"):
            with self.assertRaises(HTTPException) as caught:
                main.research(main.ResearchRequest(
                    niche="restaurants", location="London", service="Video Editing", quantity=5
                ))
        self.assertEqual(caught.exception.status_code, 503)

    def test_missing_social_links_do_not_create_positive_score_bonus(self):
        candidate = {
            "name": "Cafe Home",
            "url": "https://cafe.test/",
            "snippet": "WRONG DIRECTORY CONTEXT - unrelated business",
        }
        html = "<html><head><title>Corner Cafe</title></head><body>Independent cafe serving breakfast and lunch.<a href=\"/menu\">Menu</a><a href=\"mailto:abc@sentry-next.wixpress.com\">Email</a><a href=\"mailto:example@mysite.com\">Example</a></body></html>"
        with patch.object(main, "get", return_value=html):
            lead = main.inspect_site(candidate, "Video Editing", "restaurants")
        self.assertIsNotNone(lead)
        self.assertEqual(lead["score"], 50)
        self.assertEqual(lead["email"], "")
        self.assertNotIn("WRONG DIRECTORY CONTEXT", lead["snippet"])
        self.assertIn("Independent cafe", lead["snippet"])
        self.assertTrue(any("does not confirm" not in item.lower() for item in lead["evidence"]))


    def test_owner_perspective_recommends_enquiry_automation_with_caveat(self):
        candidate = {
            "name": "Harbor Cafe",
            "url": "https://harbor-cafe.example/",
            "snippet": "Cafe restaurant in London",
        }
        html = """<html><head><title>Harbor Cafe</title></head><body>
        Independent cafe restaurant serving breakfast and lunch.
        <a href="/contact">Contact us</a><a href="mailto:hello@harbor-cafe.example">Email</a>
        </body></html>"""
        with patch.object(main, "get", return_value=html):
            lead = main.inspect_site(candidate, "Business Automation", "restaurants", None, "London")
        self.assertIsNotNone(lead)
        self.assertEqual(lead["recommended_automation"], "Enquiry capture and follow-up CRM")
        self.assertIn("may", lead["owner_problem_hypothesis"])
        self.assertIn("Ask how", lead["discovery_question"])
        self.assertIn("Hypothesis", lead["diagnosis_confidence"])
        self.assertTrue(lead["demo_plan"])

    def test_owner_perspective_does_not_claim_missing_homepage_form_proves_lost_leads(self):
        candidate = {
            "name": "Northside Dental",
            "url": "https://northside-dental.example/",
            "snippet": "Dental clinic in London",
        }
        html = """<html><head><title>Northside Dental Clinic</title></head><body>
        Dental clinic offering checkups and cosmetic dentistry.
        <a href="mailto:hello@northside-dental.example">Contact</a>
        </body></html>"""
        with patch.object(main, "get", return_value=html):
            lead = main.inspect_site(candidate, "Business Automation", "dentists", None, "London")
        self.assertIsNotNone(lead)
        self.assertEqual(lead["recommended_automation"], "Appointment and reminder workflow")
        self.assertTrue(any("does not prove" in item["signal"] for item in lead["owner_signals"]))



    def test_worldwide_business_niche_matches_public_enquiry_signals(self):
        matched, hits = main.niche_evidence("businesses", "Contact our team to request a quote for our services")
        self.assertTrue(matched)
        self.assertTrue(hits)

    def test_worldwide_search_spans_multiple_regions(self):
        request = main.ResearchRequest(
            niche="businesses", location="Worldwide",
            service="Business Automation", quantity=5
        )
        queries = main.build_search_queries(request)
        self.assertEqual(len(queries), 3)
        self.assertTrue(any("United Kingdom" in query for query in queries))
        self.assertTrue(any("India" in query for query in queries))
        self.assertTrue(any("Australia" in query for query in queries))



if __name__ == "__main__":
    unittest.main()
