"""Browser verification of real synthetic reconstruction jobs and their persisted results."""

import os
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ORIGIN = os.environ.get("DACIA_RECONSTRUCTION_BASE_URL")
BASE = "/api/v1/reconstructions"
READABILITY = Path(__file__).with_name("readability.js").read_text(encoding="utf-8")
STATES = {"two_copy": "Two copies", "one_copy": "One copy", "unresolved": "Unresolved", "conflict": "Conflict"}


@unittest.skipUnless(ORIGIN, "Set DACIA_RECONSTRUCTION_BASE_URL to opt in to real synthetic jobs")
class ReconstructionBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(executable_path=os.environ.get("DACIA_CHROMIUM_EXECUTABLE"))
        cls.addClassCleanup(cls.browser.close)

    def page(self):
        context = self.browser.new_context(base_url=ORIGIN, accept_downloads=True)
        self.addCleanup(context.close)
        page = context.new_page()
        self.errors = []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(self.errors, []))
        return page

    def section(self, page, family):
        page.goto(f"/reports/{family}")
        link = page.get_by_role("link", name="Run reconstruction", exact=True)
        expect(link).to_have_attribute("href", "#live-reconstruction")
        link.click()
        expect(page).to_have_url(re.compile(r"#live-reconstruction$"))
        panel = page.get_by_role("region", name="Live reconstruction", exact=True)
        expect(panel.get_by_role("heading", name="Live reconstruction")).to_be_in_viewport()
        return panel

    def start(self, page, panel, family, method="mendelian"):
        with page.expect_response(lambda response: urlsplit(response.url).path == BASE
                                  and response.request.method == "POST") as emitted:
            panel.get_by_role("button", name="Calculate new reconstruction").click()
        response = emitted.value
        self.assertEqual(response.status, 202)
        job = response.json()
        self.assertEqual((job["family"], job["method"]), (family, method))
        timeout = 660_000 if method == "alphapeel-linked" else 60_000
        expect(panel.get_by_text("Completed", exact=True)).to_be_visible(timeout=timeout)
        self.assertEqual(page.evaluate(READABILITY), [], "Readable text on completed job and marker results")
        download = panel.get_by_role("link", name="Download result JSON", exact=True)
        expect(download).to_have_attribute("href", f"{BASE}/{job['id']}/result")
        return job["id"], download

    def assert_counts(self, panel, result):
        expect(panel.get_by_role("heading", name="Reconstruction summary")).to_be_visible()
        expect(panel.get_by_text(f"{result['summary']['total']:,} markers evaluated.", exact=False)).to_be_visible()
        for key, label in STATES.items():
            entry = panel.locator("dl.run-counts > div").filter(has_text=re.compile(rf"^{re.escape(label)}"))
            expect(entry.locator("dd")).to_have_text(f"{result['summary'][key]:,}")

    def test_all_families_compute_show_marker_evidence_and_restore_the_same_job(self):
        page = self.page()
        for family in ("wallachia", "transylvania", "olt"):
            with self.subTest(family=family):
                panel = self.section(page, family)
                expect(panel.get_by_role("heading", name="Reconstruction summary")).to_have_count(0)
                capability = page.request.get(f"{BASE}/methods?family={family}")
                self.assertTrue(capability.ok)
                methods = capability.json()["methods"]
                selector = panel.get_by_role("combobox", name="Reconstruction method")
                if "alphapeel-linked" in methods:
                    expect(selector).to_have_value("mendelian")
                    expect(selector.get_by_role("option", name="AlphaPeel linked markers")).to_have_count(1)
                else:
                    expect(selector).to_have_count(0)
                job_id, download = self.start(page, panel, family)
                artifact = page.request.get(f"{BASE}/{job_id}/result")
                self.assertTrue(artifact.ok)
                result = artifact.json()
                self.assertEqual(result["family"], family)
                self.assert_counts(panel, result)

                panel.get_by_role("button", name="View marker results").click()
                table = panel.get_by_role("table", name="Marker results")
                expect(table.get_by_role("row")).to_have_count(26)
                if family == "olt":
                    panel.get_by_role("button", name="Next page", exact=True).click()
                    expect(table.get_by_role("rowheader").first).to_have_text(result["calls"][25]["marker_id"])
                marker = next(call for call in result["calls"] if call["state"] == "one_copy")
                search = panel.get_by_role("searchbox", name="Search markers")
                search.fill(marker["marker_id"])
                panel.get_by_role("combobox", name="Filter by state").select_option("one_copy")
                row = table.get_by_role("row").filter(
                    has=page.get_by_role("rowheader", name=marker["marker_id"], exact=True))
                expect(row.locator("th, td")).to_have_text([
                    marker["marker_id"], f"{marker['chromosome']}:{marker['position']:,}",
                    f"{marker['ref_allele']} / {marker['alt_allele']}", "One copy",
                    " / ".join(marker["alleles"]), ", ".join(map(str, marker["feasible_alt_dosages"])),
                ])
                search.fill("no-such-marker")
                expect(panel.get_by_text("No markers match this filter.", exact=True)).to_be_visible()

                with page.expect_download() as downloaded:
                    download.click()
                file = downloaded.value
                self.assertEqual(file.suggested_filename, f"dacia-{family}-{job_id}.json")
                self.assertEqual(Path(file.path()).read_bytes(), artifact.body())

                with page.expect_response(lambda response: urlsplit(response.url).path == f"{BASE}/{job_id}"
                                          and response.request.method == "GET") as restored:
                    page.reload()
                self.assertEqual(restored.value.json()["id"], job_id)
                expect(panel.get_by_text("Completed", exact=True)).to_be_visible()
                expect(download).to_have_attribute("href", f"{BASE}/{job_id}/result")
                self.assert_counts(panel, result)

    def test_start_error_can_retry_against_the_real_service(self):
        page = self.page()
        panel = self.section(page, "wallachia")
        path = f"**{BASE}"
        page.route(path, lambda route: route.fulfill(status=503, json={
            "code": "reconstruction_unavailable", "message": "Synthetic queue is temporarily unavailable.",
        }))
        panel.get_by_role("button", name="Calculate new reconstruction").click()
        expect(panel.get_by_role("alert")).to_contain_text("Could not start the reconstruction.")
        expect(panel.get_by_role("heading", name="Reconstruction summary")).to_have_count(0)
        page.unroute(path)
        self.start(page, panel, "wallachia")
        expect(panel.get_by_role("alert")).to_have_count(0)
        expect(panel.get_by_role("heading", name="Reconstruction summary")).to_be_visible()

    @unittest.skipUnless(os.environ.get("DACIA_TEST_LINKED_WORKER") == "1",
                         "Requires the separately installed Olt AlphaPeel worker")
    def test_linked_worker_completes_from_report_and_retains_probabilities(self):
        page = self.page()
        panel = self.section(page, "olt")
        panel.get_by_role("combobox", name="Reconstruction method").select_option("alphapeel-linked")
        job_id, download = self.start(page, panel, "olt", "alphapeel-linked")
        artifact = page.request.get(f"{BASE}/{job_id}/result")
        self.assertTrue(artifact.ok)
        result = artifact.json()
        self.assertEqual(result["provenance"]["observer_count"], 86)
        self.assertEqual(result["summary"], {
            "total": 2464, "two_copy": 2437, "one_copy": 26, "unresolved": 1, "conflict": 0,
        })
        page.reload()
        expect(download).to_be_visible()
        panel.get_by_role("button", name="View marker results").click()
        table = panel.get_by_role("table", name="Marker results")
        expect(table.get_by_role("columnheader", name="Genotype probabilities")).to_be_visible()
        marker = result["calls"][0]
        expect(table.get_by_role("rowheader").first).to_have_text(marker["marker_id"])
        displayed = table.get_by_role("row").nth(1).locator("td").last.inner_text()
        self.assertEqual([float(value) for value in displayed.split(" / ")], marker["probabilities"])


if __name__ == "__main__":
    unittest.main()
