"""Browser integration for the two public synthetic research reports."""

import os
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


BASE_URL = os.environ.get("DACIA_WEB_BASE_URL", "http://127.0.0.1:5173")
CHECKPOINTS = os.environ.get("DACIA_WEB_CHECKPOINTS")
FAMILIES = ("wallachia", "transylvania")


class ReportBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=os.environ.get("DACIA_CHROMIUM_EXECUTABLE"),
        )
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page_errors = []

    def tearDown(self):
        self.assertEqual(self.page_errors, [], "Unexpected report page errors")

    def open_page(self, *, mobile=False):
        viewport = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 1000}
        context = self.browser.new_context(
            base_url=BASE_URL, viewport=viewport, is_mobile=mobile, has_touch=mobile,
            accept_downloads=True, color_scheme="light",
        )
        self.addCleanup(context.close)
        page = context.new_page()
        page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        return page

    def open_report(self, page, family):
        route = f"/reports/{family}"
        response = page.request.get(route + ".json")
        self.assertEqual(response.status, 200)
        report = response.json()
        self.assertEqual(report["id"], family)
        expect(page).to_have_url(re.compile(rf"{route}/?$"))
        expect(page.get_by_role("heading", name=report["title"], level=1, exact=True)).to_be_visible()
        return report

    @staticmethod
    def family_link(page, family):
        return page.get_by_role("link", name=re.compile(family, re.I)).and_(
            page.locator(f'a[href="/reports/{family}"]'),
        )

    def checkpoint(self, page, filename):
        if CHECKPOINTS:
            directory = Path(CHECKPOINTS)
            directory.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=directory / filename, animations="disabled")

    def test_homepage_research_reports_and_family_switch(self):
        page = self.open_page()
        response = page.goto("/")
        self.assertTrue(response and response.ok)
        expect(page.get_by_role("heading", name="Family tree", level=1)).to_be_visible()
        reports = page.get_by_role("link", name="Research reports", exact=True)
        expect(reports).to_have_attribute("href", "/reports")

        page.keyboard.press("Tab")
        expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
        for _ in range(6):
            if reports.evaluate("link => link === document.activeElement"):
                break
            page.keyboard.press("Tab")
        expect(reports).to_be_focused()
        page.keyboard.press("Enter")
        expect(page).to_have_url(re.compile(r"/reports/?$"))

        for family in FAMILIES:
            expect(self.family_link(page, family)).to_be_visible()
        self.family_link(page, "wallachia").click()
        report = self.open_report(page, "wallachia")
        self.assertRegex(report["title"], r"[TȚ]epeș")
        self.checkpoint(page, "report-wallachia-desktop.png")

        self.family_link(page, "transylvania").click()
        self.open_report(page, "transylvania")
        page.go_back()
        self.open_report(page, "wallachia")

    def test_refresh_pedigree_metric_table_and_direct_pdf_download(self):
        page = self.open_page()
        for family in FAMILIES:
            with self.subTest(family=family):
                page.goto(f"/reports/{family}")
                report = self.open_report(page, family)
                main = page.get_by_role("main")
                evidence, model = report["evidence"], report["model"]
                metrics = main.get_by_role("table", name="Metric comparison", exact=True)
                expected_metrics = (
                    ("Both copies", evidence["both"], evidence["scorable"]),
                    ("One copy", evidence["one"], evidence["scorable"]),
                    ("Neither copy", evidence["neither"], evidence["scorable"]),
                    ("Accepted full calls (call coverage)", model["accepted"], evidence["scorable"]),
                    ("Correct full calls among accepted calls", model["correct"], model["accepted"]),
                    ("Correct full calls across all scorable loci", model["correct"], evidence["scorable"]),
                )
                for label, count, denominator in expected_metrics:
                    row = metrics.get_by_role("row").filter(has=page.get_by_role("rowheader", name=label, exact=True))
                    cells = row.get_by_role("cell")
                    expect(cells.nth(0)).to_have_text(format(count, ","))
                    expect(cells.nth(1)).to_have_text(format(denominator, ","))

                section = next(section for section in report["sections"] if section["id"] == "relative-comparison")
                comparison = main.get_by_role("table", name=section["title"], exact=True)
                expected_rows = section["table"]["rows"]
                expect(comparison.get_by_role("columnheader")).to_have_text(section["table"]["columns"])
                expect(comparison.get_by_role("row")).to_have_count(len(expected_rows) + 1)
                for index, row in enumerate(expected_rows, 1):
                    cells = comparison.get_by_role("row").nth(index).locator("th, td")
                    expect(cells).to_have_text(list(map(str, row)))

                pedigree = page.get_by_role("link", name="Pedigree", exact=True)
                pedigree.click()
                expect(main.get_by_role("heading", name="Family pedigree", exact=True)).to_be_visible()
                tree = main.get_by_role("region", name="Family tree canvas", exact=True)
                expect(tree).to_be_visible()
                main.get_by_role("button", name="Table", exact=True).click()
                target = next(person["label"] for person in report["pedigree"]["persons"]
                              if person["id"] == report["target_id"])
                family_table = main.get_by_role("region", name="Relationship table", exact=True)
                expect(family_table.get_by_role("button", name=target, exact=True).first).to_be_visible()
                self.assertGreater(family_table.get_by_role("row").count(), 1)

                link = page.get_by_role("link", name="Download PDF", exact=True)
                href = link.get_attribute("href")
                self.assertEqual(urlsplit(href).path, f"/reports/{family}.pdf")
                response = page.request.get(href)
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers["content-type"].split(";")[0], "application/pdf")
                with page.expect_download() as event:
                    link.click()
                download = event.value
                self.assertIsNone(download.failure())
                self.assertEqual(download.suggested_filename, f"{family}.pdf")
                payload = Path(download.path()).read_bytes()
                self.assertEqual(payload, response.body())
                self.assertTrue(payload.startswith(b"%PDF-"))

    def test_mobile_report_navigation_and_no_page_overflow(self):
        page = self.open_page(mobile=True)
        page.goto("/reports/transylvania")
        report = self.open_report(page, "transylvania")
        expect(page.get_by_role("link", name="Download PDF", exact=True)).to_be_in_viewport()
        self.checkpoint(page, "report-transylvania-mobile.png")
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
        self.family_link(page, "wallachia").tap()
        wallachia = self.open_report(page, "wallachia")
        self.assertNotEqual(report["target_id"], wallachia["target_id"])
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)


if __name__ == "__main__":
    unittest.main()
