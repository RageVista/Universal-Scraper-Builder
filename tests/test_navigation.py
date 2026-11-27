import unittest
from unittest.mock import patch, Mock
from universal_scraper_builder.core.navigation import navigate_pages

class NavigationTests(unittest.TestCase):
    def test_limit_and_cleanup(self):
        driver = Mock()
        driver.current_url = "https://example.org/"
        driver.page_source = "first"
        def click(*args):
            driver.page_source = "second"
            return True
        with patch("universal_scraper_builder.core.navigation.click_element", side_effect=click) as action:
            pages = list(navigate_pages(driver.current_url, "button", 2, driver_factory=lambda:driver))
        self.assertEqual([p.html for p in pages], ["first","second"])
        action.assert_called_once()
        driver.quit.assert_called_once()

    def test_missing_button(self):
        driver = Mock(current_url="https://example.org/",page_source="first")
        with patch("universal_scraper_builder.core.navigation.click_element",return_value=False):
            self.assertEqual(len(list(navigate_pages(driver.current_url,"button",3,driver_factory=lambda:driver))),1)
        driver.quit.assert_called_once()

    def test_repeated_page(self):
        driver = Mock(current_url="https://example.org/",page_source="first")
        with patch("universal_scraper_builder.core.navigation.click_element",return_value=True):
            self.assertEqual(len(list(navigate_pages(driver.current_url,"button",3,driver_factory=lambda:driver))),1)
        driver.quit.assert_called_once()

    def test_growth_limit(self):
        from universal_scraper_builder.core.navigation import navigate_growth
        driver = Mock(current_url="https://example.org/",page_source="initial")
        with patch("universal_scraper_builder.core.navigation.wait_for_growth",side_effect=[10,20,30]), patch("universal_scraper_builder.core.navigation.click_load_more",return_value=True) as click:
            pages=list(navigate_growth(driver.current_url,"load_more",".item","button",2,driver_factory=lambda:driver))
        self.assertEqual(len(pages),3)
        self.assertEqual(click.call_count,2)
        driver.quit.assert_called_once()

    def test_scroll_idle(self):
        from universal_scraper_builder.core.navigation import navigate_growth
        driver=Mock(current_url="https://example.org/",page_source="initial")
        with patch("universal_scraper_builder.core.navigation.wait_for_growth",side_effect=[10,10,10]):
            pages=list(navigate_growth(driver.current_url,"scroll",".item",max_actions=8,idle_limit=2,driver_factory=lambda:driver))
        self.assertEqual(len(pages),1)
        self.assertEqual(driver.execute_script.call_count,2)
        driver.quit.assert_called_once()

    def test_missing_load_more(self):
        from universal_scraper_builder.core.navigation import navigate_growth
        driver=Mock(current_url="https://example.org/",page_source="initial")
        with patch("universal_scraper_builder.core.navigation.wait_for_growth",return_value=10), patch("universal_scraper_builder.core.navigation.click_load_more",return_value=False):
            self.assertEqual(len(list(navigate_growth(driver.current_url,"load_more",".item","button",driver_factory=lambda:driver))),1)
        driver.quit.assert_called_once()

    def test_cancel_growth(self):
        from threading import Event
        from universal_scraper_builder.core.navigation import navigate_growth
        driver=Mock(current_url="https://example.org/",page_source="initial")
        cancel=Event()
        with patch("universal_scraper_builder.core.navigation.wait_for_growth",return_value=10):
            pages=navigate_growth(driver.current_url,"scroll",".item",cancel=cancel,driver_factory=lambda:driver)
            next(pages)
            cancel.set()
            with self.assertRaises(InterruptedError):
                next(pages)
        driver.quit.assert_called_once()
