import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from universal_scraper_builder.core.history import HistoryStore,domain_only,summarize

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"history.sqlite3"
        self.store=HistoryStore(self.path)

    def test_domain(self):
        self.assertEqual(domain_only("https://user:secret@example.org/private?token=123#x"),"example.org")

    def test_invalid_domain(self):
        self.assertEqual(domain_only("file:///tmp/example"),"")

    def test_domain_only_record(self):
        self.store.record("Website","example.org","ignored","https://example.org/private?q=secret","Analysed")
        self.assertNotIn("secret",str(self.store.rows()))
        self.assertNotIn("private",str(self.store.rows()))

    def test_bad_reference(self):
        with self.assertRaises(ValueError):
            self.store.record("Website","https://example.org/path","x","https://example.org/path")

    def test_persistence(self):
        self.store.record("Workflow","Books","Books","https://example.org","Completed",65,0,9.4)
        self.assertEqual(HistoryStore(self.path).rows()[0]["records"],65)

    def test_latest(self):
        self.store.record("Workflow","Books","Books",status="Completed",records=65,errors=0)
        self.store.record("Workflow","Books","Books",status="Stopped",records=2,errors=0)
        self.assertEqual(len(self.store.rows()),1)
        self.assertEqual(self.store.rows()[0]["status"],"Stopped")

    def test_open_preserves_summary(self):
        self.store.record("Workflow","Books","Books",status="Completed",records=65,errors=0)
        self.store.record("Workflow","Books","Books")
        self.assertEqual(self.store.rows()[0]["records"],65)

    def test_pin(self):
        self.store.record("Workflow","A","A")
        self.store.record("Workflow","B","B")
        self.store.pin("Workflow","A",True)
        self.assertEqual(self.store.rows()[0]["ref"],"A")

    def test_bound(self):
        self.store.LIMIT=2
        for name in ("A","B","C"):
            self.store.record("Workflow",name,name)
        self.assertEqual(len(self.store.rows()),2)

    def test_remove(self):
        self.store.record("Site","1","Test")
        self.store.remove("Site","1")
        self.assertEqual(self.store.rows(),[])

    def test_clear(self):
        self.store.record("Site","1","Test")
        self.store.pin("Site","1",True)
        self.store.clear()
        self.assertEqual(self.store.rows(),[])

    def test_summary(self):
        self.assertEqual(summarize({"stages":[{"records":[1,2],"errors":[]},{"records":[3],"errors":[1]}]}),(3,1))
