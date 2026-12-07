import tempfile
import unittest
from pathlib import Path
from universal_scraper_builder.core.process_storage import save_process, load_process, decode_process, MAX_BYTES
from universal_scraper_builder.core.process_plan import PageDraft
from universal_scraper_builder.core.following_process import validate_field

class ProcessStorageTests(unittest.TestCase):
    def test_roundtrip(self):
        drafts = [PageDraft("Directory", "https://example.com/", fields=[validate_field("url","a","href",True)], container="article", next_selector="a.next", max_pages=3), PageDraft("Details","https://example.com/book",fields=[validate_field("title","h1")],source_field="url",max_inputs=60)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"process.json"
            save_process(path,drafts,"sample",5)
            self.assertEqual(load_process(path),(drafts,"sample",5))
    def test_incomplete_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"draft.json"
            save_process(path,[PageDraft("Directory")],"full",5)
            self.assertEqual(load_process(path)[0],[PageDraft("Directory")])
    def test_invalid_version(self):
        with self.assertRaises(ValueError):
            decode_process({"version":2})
    def test_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"bad.json"
            path.write_text("not json")
            with self.assertRaises(ValueError):
                load_process(path)
    def test_size_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"large.json"
            path.write_bytes(b"x"*(MAX_BYTES+1))
            with self.assertRaises(ValueError):
                load_process(path)
    def test_invalid_save_preserves_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"process.json"
            save_process(path,[PageDraft("Directory")],"full",5)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                save_process(path,[PageDraft("Directory", "https://user:pass@example.com")],"full",5)
            self.assertEqual(path.read_bytes(),before)
