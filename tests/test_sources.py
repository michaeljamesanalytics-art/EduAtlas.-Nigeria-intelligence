"""Regression tests for EduAtlas source classification and official-page parsing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from update_feeds import parse_ubec_listing, classify, valid_url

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

    def test_ubec_official_listing(self):
        raw = {'blogs': [{'title': 'UBEC Commissions Digital Learning Centres Nationwide',
                          'slug': 'ubec_commissions_digital_learning_centres_nationwide',
                          'summary': 'Official programme statement',
                          'createdAt': '2026-10-13T15:25:31.000Z'}],
               'totalPages': 1}
        rows = parse_ubec_listing(raw)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['date'], '2026-10-13')
        self.assertEqual(rows[0]['agency'], 'UBEC')
        self.assertEqual(rows[0]['status'], 'Unreviewed discovery')
        self.assertEqual(rows[0]['url'], 'https://ubec.gov.ng/news/ubec_commissions_digital_learning_centres_nationwide')

    def test_ubec_reject_undated_records(self):
        rows = parse_ubec_listing({'blogs':[{'title':'Undated','slug':'undated_story','createdAt':None}]})
        self.assertEqual(rows, [])

    def test_ubec_reject_malformed_response(self):
        with self.assertRaises(ValueError):
            parse_ubec_listing({'message':'Unavailable'})


if __name__=="__main__":
    unittest.main()
