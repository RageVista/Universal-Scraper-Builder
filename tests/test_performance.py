import unittest
from time import perf_counter
from universal_scraper_builder.core.performance import parent_index,elapsed_ms,display_rows,preview_refresh_due

class PerformanceTests(unittest.TestCase):
    def test_parent_index(self):
        a={"id":"a","data":{}}
        self.assertIs(parent_index({"stages":[{"records":[a]}]})["a"],a)

    def test_parent_order(self):
        a={"id":"x","data":{"title":["first"]}}
        b={"id":"x","data":{"title":["second"]}}
        self.assertIs(parent_index({"stages":[{"records":[a,b]}]})["x"],a)

    def test_empty_index(self):
        self.assertEqual(parent_index({}),{})

    def test_index_skips_missing(self):
        self.assertEqual(parent_index({"stages":[{"records":[{}]}]}),{})

    def test_elapsed(self):
        self.assertGreaterEqual(elapsed_ms(perf_counter()),0)

    def test_display_limit(self):
        rows=list(range(6000))
        self.assertEqual(len(display_rows(rows)),5000)
        self.assertEqual(len(rows),6000)

    def test_first_preview(self):
        self.assertTrue(preview_refresh_due(1,0,0))

    def test_coalesce(self):
        self.assertFalse(preview_refresh_due(2,1,0.01))

    def test_refresh_interval(self):
        self.assertTrue(preview_refresh_due(2,1,0.3))

    def test_no_duplicate(self):
        self.assertFalse(preview_refresh_due(2,2,1))
