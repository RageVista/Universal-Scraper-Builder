import unittest
from unittest.mock import Mock, patch
from threading import Event
from universal_scraper_builder.core.browser_actions import prepare_actions, run_actions

class BrowserActionTests(unittest.TestCase):
    def test_variable(self):
        self.assertEqual(prepare_actions([{"action":"enter_text","selector":"#q","value":"{search_term}"}],{"search_term":"Python"})[0]["value"],"Python")
        with self.assertRaises(ValueError):
            prepare_actions([{"action":"enter_text","selector":"#q","value":"{missing}"}],{})
    def test_remember_required(self):
        with self.assertRaises(ValueError):
            prepare_actions([{"action":"wait_url_changed"}],{})
        with self.assertRaises(ValueError):
            prepare_actions([{"action":"wait_content_changed","selector":"#results"}],{})
    def test_search_sequence(self):
        driver=Mock(current_url="https://example.org/",page_source="results")
        el=Mock()
        el.is_displayed.return_value=True
        el.is_enabled.return_value=True
        el.get_attribute.return_value=None
        driver.find_elements.return_value=[el]
        steps=[{"action":"clear_input","selector":"#q"},{"action":"enter_text","selector":"#q","value":"{search_term}"},{"action":"click","selector":"#go"},{"action":"capture"}]
        pages=list(run_actions(driver.current_url,steps,{"search_term":"Python"},driver_factory=lambda:driver))
        el.clear.assert_called_once()
        el.send_keys.assert_called_once_with("Python")
        el.click.assert_called_once()
        self.assertEqual(len(pages),1)
        driver.quit.assert_called_once()
    def test_timeout_cleanup(self):
        driver=Mock(current_url="https://example.org/")
        with patch("universal_scraper_builder.core.browser_actions.wait_until",side_effect=TimeoutError("missing")):
            with self.assertRaisesRegex(RuntimeError,"Step 1"):
                list(run_actions(driver.current_url,[{"action":"wait_visible","selector":"#missing"}],driver_factory=lambda:driver))
        driver.quit.assert_called_once()
    def test_cancel_before_launch(self):
        cancel=Event()
        cancel.set()
        factory=Mock()
        with self.assertRaises(InterruptedError):
            list(run_actions("https://example.org/",[{"action":"capture"}],cancel=cancel,driver_factory=factory))
        factory.assert_not_called()
