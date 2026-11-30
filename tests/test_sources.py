"""Regression tests for EduAtlas source classification and official-page parsing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from update_feeds import UBECPage, ubec_date, classify, valid_url

class DiscoveryTests(unittest.TestCase):
    def test_scholarship_not_mislabeled_as_foundational(self):
        self.assertEqual(classify("Commonwealth scholarship and fellowship interviews", "Federal Ministry of Education"), "Tertiary education")

    def test_reading_assessment(self):
        self.assertEqual(classify("Primary school literacy and numeracy results", "Foundational learning"), "Foundational learning")

    def test_budget(self):
        self.assertEqual(classify("Education budget disbursement report", "Released funds"), "Public finance")

    def test_unknown_governance(self):
        self.assertEqual(classify("National council deliberations", "Meeting communiqué"), "Governance")

    def test_official_domain_validation(self):
        self.assertTrue(valid_url("https://ubec.gov.ng/news/test", {"ubec.gov.ng"}))
        self.assertFalse(valid_url("https://fake-ubec.gov.ng/news/test", {"ubec.gov.ng"}))
        self.assertFalse(valid_url("http://ubec.gov.ng/news/test", {"ubec.gov.ng"}))

    def test_ubec_news_html(self):
        page = UBECPage()
        page.feed('<a href="/news/verified_story">Read more</a><a href="https://untrusted.example/news/story">Outside</a>')
        self.assertEqual(page.links, ["/news/verified_story"])

    def test_ubec_publication_date(self):
        page = UBECPage()
        page.feed('<meta property="article:published_time" content="2026-10-13T11:30:00+01:00"><h1>School infrastructure update</h1>')
        self.assertEqual(ubec_date(page), "2026-10-13")

    def test_ubec_visible_fallback_date(self):
        page = UBECPage()
        page.feed('<div>calendar_month 13th Oct, 2026</div><h1>Digital centres commissioned</h1>')
        self.assertEqual(ubec_date(page), "2026-10-13")

    def test_no_invented_publication_date(self):
        page = UBECPage()
        page.feed("<h1>Undated story</h1><p>We report developments every year.</p>")
        self.assertIsNone(ubec_date(page))

if __name__=="__main__":
    unittest.main()
