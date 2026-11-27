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
