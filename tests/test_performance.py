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
