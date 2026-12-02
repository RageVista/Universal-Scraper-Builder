import unittest
from universal_scraper_builder.core.performance import performance_summary

class PerformanceTests(unittest.TestCase):
    def test_empty(self):
        s=performance_summary([],[])
        self.assertEqual(s["total"],0)
        self.assertIsNone(s["success_rate"])
        self.assertIsNone(s["recovery_rate"])
        self.assertIsNone(s["average_ms"])

    def test_fetch_counts_and_modes(self):
        rows=[{"method":"requests","outcome":"error","duration_ms":10},
              {"method":"requests","outcome":"success","duration_ms":30},
              {"method":"selenium","outcome":"success","duration_ms":50},
              {"method":"selenium","outcome":"cancelled","duration_ms":10}]
        s=performance_summary(rows,[])
        self.assertEqual((s["total"],s["success"],s["error"],s["cancelled"]),(4,2,1,1))
        self.assertEqual(s["success_rate"],50)
        self.assertEqual(s["average_ms"],25)
        self.assertEqual(s["methods"]["requests"]["average_ms"],20)
        self.assertEqual([r["duration_ms"] for r in s["slowest"]],[50,30,10,10])

    def test_retry_rates_separate(self):
        rows=[{"kind":"worker","status":v} for v in ["Retry fetching","Recovered","Retry fetching","Retry failed","Retry waiting"]]
        s=performance_summary([],rows)
        self.assertEqual((s["retry_attempts"],s["recovered"],s["retry_failed"]),(2,1,1))
        self.assertEqual(s["recovery_rate"],50)
        self.assertEqual(s["total"],0)

    def test_stage_pairing(self):
        rows=[{"run_id":"a","stage_id":"x","kind":"stage","elapsed_ms":100},
              {"run_id":"b","stage_id":"x","kind":"stage","elapsed_ms":0},
              {"run_id":"a","stage_id":"x","kind":"stage_end","elapsed_ms":150,"name":"Directory","done":1,"total":1},
              {"run_id":"b","stage_id":"x","kind":"stage_end","elapsed_ms":200,"name":"Directory"},
              {"run_id":"c","stage_id":"x","kind":"stage_end","elapsed_ms":500}]
        s=performance_summary([],rows)
        self.assertEqual([r["duration_ms"] for r in s["stages"]],[50,200])

    def test_throughput(self):
        rows=[{"timestamp":"2026-01-01T00:00:00+00:00","duration_ms":1000},
              {"timestamp":"2026-01-01T00:00:01+00:00","duration_ms":1000}]
        self.assertEqual(performance_summary(rows,[])["observed_fetches_per_s"],1)

import unittest
from time import perf_counter
from universal_scraper_builder.core.performance import parent_index,elapsed_ms,display_rows,preview_refresh_due

class RenderingPerformanceTests(unittest.TestCase):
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
