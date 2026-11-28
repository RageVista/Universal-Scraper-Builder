import unittest
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import snapshot
from universal_scraper_builder.core.workflow_verification import bounded_stages,confidence_report,compare_reports

class VerificationTests(unittest.TestCase):
    def stage(self):
        return snapshot(SiteConfig("Test","https://example.org/",selectors={"name":{"selector":"h1","attribute":"text","value_type":"text"}},max_pages=5),"Test")
    def test_bounds(self):
        s=self.stage()
        s.max_inputs=20
        b=bounded_stages([s])[0]
        self.assertEqual((b.config.max_pages,b.max_inputs,b.workers),(2,3,1))
        self.assertEqual(s.config.max_pages,5)
    def test_browser_rejected(self):
        s=self.stage()
        s.config.fetch_mode="selenium"
        with self.assertRaises(ValueError):
            bounded_stages([s])
    def test_coverage(self):
        s=self.stage()
        report={"stages":[{"id":s.id,"records":[{"url":"https://example.org/a","data":{"name":["A"]}},{"url":"https://example.org/b","data":{"name":[]}}],"pages":[{},{}],"errors":[]}]}
        result=confidence_report([s],report)
        self.assertEqual(result["score"],50)
        self.assertEqual(result["stages"][0]["fields"][0]["pages"],1)
    def test_parity(self):
        a={"status":"completed","stages":[]}
        self.assertTrue(compare_reports(a,a))
        self.assertFalse(compare_reports(a,{"status":"stopped","stages":[]}))
