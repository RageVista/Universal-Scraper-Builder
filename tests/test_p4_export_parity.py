"""End-to-end standalone exports against a deterministic local HTTP fixture."""
import json
import subprocess
import sys
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import snapshot, run_workflow
from universal_scraper_builder.core.workflow_export import generate_workflow_script
from universal_scraper_builder.core.generator import generate_script
from universal_scraper_builder.core.transformations import approve_custom_code, validate_extracted_values
from universal_scraper_builder.core.analyzer import page_result

HTML = '<h1>Sample Book</h1><p class="price">£51.77</p><p class="stock">In stock (22 available)</p><p class="rating star-rating Three"></p><img src="/media/book.jpg?size=large">'
CODE = "def transform(value):\n    return {'THREE':'3'}[value.strip()]"
RULES = {
    "name":{"selector":".missing","fallbacks":["h1"],"validations":[{"op":"required"}]},
    "price":{"selector":".price","transformations":[{"op":"remove","a":"£"}],"validations":[{"op":"numeric_range","a":"0","b":"100"}]},
    "availability":{"selector":".stock","conditions":[{"operator":"contains","match":"In stock","action":"replace","replacement":"Available","otherwise":"replace","else_replacement":"Unavailable"}]},
    "quantity":{"selector":".stock","transformations":[{"op":"regex_extract","a":r"\d+"}]},
    "filename":{"selector":"img","attribute":"src","value_type":"text","transformations":[{"op":"url_filename"},{"op":"regex_replace","a":r"\.jpg$","b":""}]},
    "rating":{"selector":".rating","attribute":"class","transformations":[{"op":"remove","a":"rating star-rating"},{"op":"strip"},{"op":"upper"}],"validations":[{"op":"allowed_values","a":"ONE\n TWO \nTHREE\nFOUR\nFIVE"}]},
    "rating_numeric":{"selector":".rating","attribute":"class","transformations":[{"op":"remove","a":"rating star-rating"},{"op":"strip"},{"op":"upper"},{"op":"custom_python","code":CODE}]},
}
EXPECTED={"name":["Sample Book"],"price":["51.77"],"availability":["Available"],"quantity":["22"],"filename":["book"],"rating":["THREE"],"rating_numeric":["3"]}

class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = ('<article><a href="/book">Book</a></article>' if self.path == "/" else HTML).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args):
        pass

class P4ExportTests(unittest.TestCase):
    def test_allowed_whitespace(self):
        self.assertEqual(validate_extracted_values(["THREE"],[{"op":"allowed_values","a":" ONE \n THREE \n"}]),(["THREE"],[]))

    def test_full_export_parity(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),FixtureHandler)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            base=f"http://127.0.0.1:{server.server_port}"
            detail=SiteConfig("Detail",base+"/book",selectors=RULES)
            directory=SiteConfig("Directory",base+"/",selectors={"link":{"selector":"a","attribute":"href","value_type":"url"}},record_container="article")
            a,b=snapshot(directory,"Directory"),snapshot(detail,"Detail")
            b.source_stage,b.source_field=a.id,"link"
            a.request_delay=b.request_delay=0
            approve_custom_code(CODE)
            expected=page_result(HTML,base+"/book",RULES)
            self.assertEqual(expected["data"],EXPECTED)
            self.assertEqual(expected["errors"],{})
            # Use injected fetcher for the native reference; exported CLI uses real local HTTP.
            from universal_scraper_builder.core.fetch import FetchedPage
            def fake(url,mode,cancel):
                return FetchedPage(url,'<article><a href="/book">Book</a></article>' if url.endswith("/") else HTML,200,mode)
            native=run_workflow([a,b],Event(),fetcher=fake)
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)
                (p/"single.py").write_text(generate_script(detail),encoding="utf-8")
                (p/"workflow.py").write_text(generate_workflow_script([a,b]),encoding="utf-8")
                for script in ("single.py","workflow.py"):
                    denied=subprocess.run([sys.executable,"-I",script],cwd=p,capture_output=True,text=True,timeout=30)
                    self.assertNotEqual(denied.returncode,0)
                    self.assertIn("--allow-custom-python",denied.stderr)
                single=subprocess.run([sys.executable,"-I","single.py","--allow-custom-python"],cwd=p,capture_output=True,text=True,encoding="utf-8",timeout=30)
                self.assertEqual(single.returncode,0,single.stderr)
                result=json.loads(single.stdout)[0]
                self.assertEqual(result["data"],EXPECTED)
                self.assertEqual(result["errors"],{})
                workflow=subprocess.run([sys.executable,"-I","workflow.py","--allow-custom-python","--output","result.json"],cwd=p,capture_output=True,text=True,timeout=30)
                self.assertEqual(workflow.returncode,0,workflow.stderr)
                report=json.loads((p/"result.json").read_text(encoding="utf-8"))
                self.assertEqual(report,native)
                self.assertEqual(report["status"],"completed")
                parent,child=[s["records"][0] for s in report["stages"]]
                self.assertEqual(child["data"],EXPECTED)
                self.assertEqual(child["parent_id"],parent["id"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
