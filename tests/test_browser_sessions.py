import unittest
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import Mock
from universal_scraper_builder.core.browser_sessions import profile_path, clear_profile, BrowserSession

class SessionTests(unittest.TestCase):
    def test_domain_profile_isolation(self):
        with TemporaryDirectory() as root:
            a=profile_path(root,"https://example.org/a","Default")
            self.assertEqual(a,profile_path(root,"https://example.org/b","default"))
            self.assertNotEqual(a,profile_path(root,"https://example.net/a","Default"))
            self.assertNotEqual(a,profile_path(root,"https://example.org/a","Other"))
            with self.assertRaises(ValueError):
                profile_path(root,"https://example.org/","../bad")
    def test_clear(self):
        with TemporaryDirectory() as root:
            p=profile_path(root,"https://example.org/","Default")
            p.mkdir(parents=True)
            (p/"test").write_text("data")
            clear_profile(root,"https://example.org/","Default")
            self.assertFalse(p.exists())
    def test_manual_resume(self):
        resume=Event()
        waiting=Mock(side_effect=lambda enabled:resume.set() if enabled else None)
        with TemporaryDirectory() as root:
            session=BrowserSession(root,"https://example.org/",manual=True,resume=resume,waiting=waiting)
            session.after_load(Mock())
            self.assertEqual([c.args[0] for c in waiting.call_args_list],[True,False])
    def test_cancel(self):
        cancel=Event()
        cancel.set()
        with TemporaryDirectory() as root:
            with self.assertRaises(InterruptedError):
                BrowserSession(root,"https://example.org/",cancel=cancel).create()
    def test_profile_lock_and_cleanup(self):
        with TemporaryDirectory() as root:
            driver=Mock()
            s=BrowserSession(root,"https://example.org/",persistent=True,driver_factory=Mock(return_value=driver))
            wrapped=s.create()
            try:
                with self.assertRaises(RuntimeError):
                    s.create()
                with self.assertRaises(RuntimeError):
                    clear_profile(root,"https://example.org/","Default")
            finally:
                wrapped.quit()
            driver.quit.assert_called_once()
            clear_profile(root,"https://example.org/","Default")
