import unittest
from universal_scraper_builder.core.media_discovery import detect_search_forms,discover_media,search_steps
from universal_scraper_builder.core.field_discovery import suggest_fields
from universal_scraper_builder.core.browser_actions import prepare_actions

class MediaDiscoveryTests(unittest.TestCase):
    def test_rating_stable(self):
        for rating in ("One","Two","Three","Four","Five"):
            fields=suggest_fields(f'<p class="star-rating {rating}"></p>',"https://example.org/")
            self.assertEqual(fields[0]["selector"],".star-rating")
    def test_search(self):
        html='<form action="/search"><input id="search" name="q"><button id="submit">Search</button></form>'
        result=detect_search_forms(html,"https://example.org/")[0]
        self.assertEqual(result["selector"],"#search")
        self.assertEqual(result["submit"],"#submit")
        steps=search_steps(result,"#results")
        self.assertEqual(steps[4]["action"],"click")
        prepare_actions(steps,{"search_term":"Python"})
    def test_login_excluded(self):
        self.assertEqual(detect_search_forms('<form><input name="search"><input type="password"></form>',"https://example.org/"),[])
    def test_media(self):
        html='<a href="/large.jpg"><img src="/small.jpg" data-full="/large.jpg"></a><a href="/albums/one">Album</a>'
        rows=discover_media(html,"https://example.org/")
        self.assertEqual({r["kind"] for r in rows},{"Image reference","Possible larger image","Direct image link candidate","Gallery page candidate"})
        self.assertTrue(all(r["example"].startswith("https://example.org/") for r in rows))
    def test_no_non_http(self):
        self.assertEqual(discover_media('<img src="data:image/png;base64,abc">',"https://example.org/"),[])
