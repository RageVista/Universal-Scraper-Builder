"""Offline end-to-end tests using real extraction and an in-memory fetcher."""
import io
import json
import unittest
import zipfile
from copy import deepcopy
from threading import Event
from unittest.mock import patch
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import Stage, run_workflow
from universal_scraper_builder.core.fetch import FetchedPage
from universal_scraper_builder.core.integration_manifest import manifest_from_workflow
from universal_scraper_builder.core.integration_mapping import project_records
from universal_scraper_builder.core.integration_compatibility import assess_compatibility
from universal_scraper_builder.core.integration_package import build_package, inspect_package
from universal_scraper_builder.core.integration_review import review_draft

PAGES = {
    "https://example.org/": '<article><h2>Atlas</h2><a href="/atlas">Details</a></article>'
                            '<article><h2>Botany</h2><a href="/botany">Details</a></article>',
    "https://example.org/atlas": "<p>Maps and geography</p>",
    "https://example.org/botany": "<p>Plants and ecosystems</p>",
}

class IntegrationPipelineTests(unittest.TestCase):
    def setUp(self):
        self.stages = [
            Stage("Directory", SiteConfig("Catalogue", "https://example.org/",
                selectors={"name":"h2","link":{"selector":"a","attribute":"href","value_type":"url"}},
                record_container="article"), id="directory", workers=1),
            Stage("Details", SiteConfig("Details","https://example.org/atlas",
                selectors={"body":"p"}), id="details", source_stage="directory",
                source_field="link", workers=2, max_inputs=2),
        ]
        self.manifest = manifest_from_workflow("Catalogue","example.org",self.stages)
        self.manifest["mapping"] = {"directory":{"title":"name","reference_urls":"link"},
            "details":{"description":"body","reference_urls":"$page_url"}}
        self.calls = []
        self.cancel = Event()
        self.network = patch("requests.sessions.Session.request", side_effect=AssertionError("Network forbidden"))
        self.network.start()
        self.addCleanup(self.network.stop)

    def fetch(self,url,mode,cancel):
        self.calls.append(url)
        return FetchedPage(url,PAGES[url],200,mode)

    def run_fixture(self,fetcher=None):
        return run_workflow(self.stages,self.cancel,fetcher=fetcher or self.fetch)

    def package(self, report):
        return build_package(self.manifest,report,provenance_matches=True)

    def test_full_pipeline(self):
        report=self.run_fixture()
        self.assertEqual(report["status"],"completed")
        self.assertCountEqual(self.calls,PAGES.keys())
        assessment=assess_compatibility(self.manifest,report,provenance_matches=True)
        self.assertTrue(assessment["draft_ready"],assessment)
        raw=self.package(report)
        inspected=inspect_package(raw)
        reviewed=review_draft(raw,[])
        self.assertEqual(inspected["manifest"],self.manifest)
        self.assertEqual(reviewed["manifest"],self.manifest)
        self.assertEqual(project_records(inspected["manifest"],report),
                         project_records(self.manifest,report))
        self.assertFalse(reviewed["registration_preview"]["execution_allowed"])

    def test_exact_projected_values(self):
        rows=project_records(self.manifest,self.run_fixture())
        self.assertEqual(len(rows),4)
        self.assertEqual([r["values"]["title"] for r in rows[:2]],["Atlas","Botany"])
        self.assertEqual([r["values"]["description"] for r in rows[2:]],
                         ["Maps and geography","Plants and ecosystems"])
        self.assertEqual([r["parent_id"] for r in rows[2:]],[r["id"] for r in rows[:2]])

    def test_deterministic_across_runs(self):
        first=self.package(self.run_fixture())
        second=self.package(self.run_fixture())
        self.assertEqual(first,second)

    def test_cancelled_run_blocks_package(self):
        self.cancel.set()
        report=self.run_fixture()
        self.assertEqual(report["status"],"stopped")
        self.assertEqual(self.calls,[])
        with self.assertRaises(ValueError):
            self.package(report)

    def test_cancel_during_fetch_blocks_package(self):
        def stopping(url,mode,cancel):
            page=self.fetch(url,mode,cancel)
            cancel.set()
            return page
        report=self.run_fixture(stopping)
        self.assertEqual(report["status"],"stopped")
        with self.assertRaises(ValueError):
            self.package(report)

    def test_fetch_failure_blocks_package(self):
        def failing(url,mode,cancel):
            if url.endswith("/botany"):
                raise ValueError("Synthetic failure")
            return self.fetch(url,mode,cancel)
        report=self.run_fixture(failing)
        self.assertEqual(report["status"],"completed with errors")
        with self.assertRaises(ValueError):
            self.package(report)

    def test_modified_mapping_blocks_export(self):
        report=self.run_fixture()
        self.manifest["mapping"]["directory"]["title"]="unknown"
        with self.assertRaises(ValueError):
            self.package(report)

    def test_stale_provenance_blocks_export(self):
        report=self.run_fixture()
        with self.assertRaises(ValueError):
            build_package(self.manifest,report,provenance_matches=False)

    def test_conflicts_never_enable(self):
        raw=self.package(self.run_fixture())
        result=review_draft(raw,[{"name":"Catalogue","domain":"example.org"}])
        self.assertEqual(result["conflict_status"],"conflict")
        self.assertEqual(result["conflicts"][0]["reasons"],["same domain","same name"])
        self.assertFalse(result["registration_preview"]["registered"])
        self.assertFalse(result["registration_preview"]["enabled"])

    def test_tampered_package_rejected_by_reviewer(self):
        raw=self.package(self.run_fixture())
        stream=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as source, zipfile.ZipFile(stream,"w") as target:
            for name in source.namelist():
                data=source.read(name)
                target.writestr(name,data+b" " if name=="manifest.json" else data)
        with self.assertRaises(ValueError):
            review_draft(stream.getvalue())

    def test_no_extracted_content_in_package(self):
        raw=self.package(self.run_fixture())
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            content=b"".join(archive.read(n) for n in archive.namelist())
        self.assertNotIn(b"Maps and geography",content)
        self.assertNotIn(b"Plants and ecosystems",content)
        self.assertNotIn(b"parent_id",content)

    def test_review_does_not_mutate_inputs(self):
        report=self.run_fixture()
        inventory=[{"name":"Other","domain":"example.net"}]
        before=deepcopy((self.manifest,report,inventory,self.stages))
        review_draft(self.package(report),inventory)
        self.assertEqual(before,(self.manifest,report,inventory,self.stages))
