"""Browser integration for public synthetic research reports and both editions."""

import hashlib
import os
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


BASE_URL = os.environ.get("DACIA_WEB_BASE_URL", "http://127.0.0.1:5173")
CHECKPOINTS = os.environ.get("DACIA_WEB_CHECKPOINTS")
FAMILIES = ("wallachia", "transylvania", "olt")
FOLLOW_UP = "linked-family-comparison"
EXTERNAL = "external-engine-comparison"
EDITIONS = {
    "guide": ("Family guide", "Download family guide PDF"),
    "technical": ("Technical report", "Download technical report PDF"),
}


def report_url(family, edition):
    suffix = "?view=technical" if edition == "technical" else ""
    return f"/reports/{family}{suffix}"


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

    def assert_report(self, page, family, edition="guide"):
        response = page.request.get(f"/reports/{family}.json")
        self.assertEqual(response.status, 200)
        report = response.json()
        self.assertEqual(report["id"], family)
        expected_url = re.escape(report_url(family, edition))
        expect(page).to_have_url(re.compile(rf"{expected_url}(?:#[^#]+)?$"))
        expect(page.get_by_role("heading", name=report["title"], level=1, exact=True)).to_be_visible()
        label, _ = EDITIONS[edition]
        panel = page.get_by_role("tabpanel", name=label, exact=True)
        expect(page.get_by_role("tab", name=label, exact=True)).to_have_attribute("aria-selected", "true")
        expect(panel).to_be_visible()
        expect(panel.get_by_text(report["editions"][edition]["intro"], exact=True)).to_be_visible()
        expect(panel.get_by_text(report["scope"], exact=True)).to_be_visible()
        return report, panel

    @staticmethod
    def family_link(page, family, edition="guide"):
        return page.get_by_role("link", name=re.compile(family, re.I)).and_(
            page.locator(f'a[href="{report_url(family, edition)}"]'),
        )

    @staticmethod
    def tab_to(page, locator, limit=18):
        for _ in range(limit):
            if locator.evaluate("element => element === document.activeElement"):
                return
            page.keyboard.press("Tab")
        expect(locator).to_be_focused()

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
        self.tab_to(page, reports)
        page.keyboard.press("Enter")
        expect(page).to_have_url(re.compile(r"/reports/?$"))

        for family in FAMILIES:
            expect(self.family_link(page, family)).to_be_visible()
        self.family_link(page, "wallachia").click()
        report, _ = self.assert_report(page, "wallachia")
        self.assertRegex(report["title"], r"[TȚ]epeș")
        self.checkpoint(page, "report-wallachia-desktop.png")

        self.family_link(page, "transylvania").click()
        self.assert_report(page, "transylvania")
        self.family_link(page, "olt").click()
        self.assert_report(page, "olt")
        page.go_back()
        self.assert_report(page, "transylvania")
        page.go_back()
        self.assert_report(page, "wallachia")

    def test_keyboard_tabs_technical_deep_link_and_family_switch(self):
        page = self.open_page()
        page.goto(report_url("wallachia", "guide"))
        self.assert_report(page, "wallachia", "guide")
        guide = page.get_by_role("tab", name="Family guide", exact=True)
        technical = page.get_by_role("tab", name="Technical report", exact=True)
        self.tab_to(page, guide)
        page.keyboard.press("ArrowRight")
        expect(technical).to_be_focused()
        self.assert_report(page, "wallachia", "technical")
        page.keyboard.press("Home")
        expect(guide).to_be_focused()
        self.assert_report(page, "wallachia", "guide")
        page.keyboard.press("End")
        expect(technical).to_be_focused()
        self.assert_report(page, "wallachia", "technical")
        page.go_back()
        self.assert_report(page, "wallachia", "guide")
        page.go_forward()
        self.assert_report(page, "wallachia", "technical")

        page.reload()
        self.assert_report(page, "wallachia", "technical")
        self.family_link(page, "transylvania", "technical").click()
        self.assert_report(page, "transylvania", "technical")
        self.family_link(page, "olt", "technical").click()
        self.assert_report(page, "olt", "technical")

    def assert_guide_metrics(self, panel, report):
        evidence, model = report["evidence"], report["model"]
        result = panel.get_by_role("region", name="What the software got right", exact=True)
        expect(result).to_contain_text(f"{model['correct']:,} of {evidence['scorable']:,}")
        expect(result).to_contain_text(f"{model['correct']:,} of {model['accepted']:,} matched the hidden answers")
        checked = f"{evidence['scorable']:,} DNA sites checked"
        figure = panel.get_by_role("figure", name=re.compile(r"^What the family evidence establishes\b"))
        expect(figure).to_contain_text(checked)
        for label, key in (("Both copies", "both"), ("One copy", "one"), ("Neither copy", "neither")):
            row = figure.get_by_role("listitem").filter(has_text=label)
            expect(row).to_contain_text(f"{evidence[key]:,} sites")
        expect(panel.get_by_role("table", name="Metric comparison", exact=True)).to_have_count(0)

    def assert_follow_up(self, page, panel, report, edition, section_id, link_name):
        section = next(section for section in report["editions"][edition]["sections"]
                       if section["id"] == section_id)
        anchor = f"#report-section-{section_id}"
        link = panel.get_by_role("link", name=link_name, exact=True)
        expect(link).to_have_attribute("href", anchor)
        link.click()
        expect(page).to_have_url(re.compile(rf"{re.escape(anchor)}$"))
        region = panel.get_by_role("region", name=section["title"], exact=True)
        expect(region.get_by_role("heading", name=section["title"], level=2, exact=True)).to_be_in_viewport()
        self.assertTrue(region.evaluate(
            "section => section.compareDocumentPosition(document.getElementById('metrics'))"
            " & Node.DOCUMENT_POSITION_FOLLOWING"
        ))
        for paragraph in section["paragraphs"]:
            expect(region.get_by_text(paragraph, exact=True)).to_be_visible()
        table = region.get_by_role("table", name=section["title"], exact=True)
        expect(table.get_by_role("columnheader")).to_have_text(section["table"]["columns"])
        expect(table.get_by_role("row")).to_have_count(len(section["table"]["rows"]) + 1)
        for index, row in enumerate(section["table"]["rows"], 1):
            expect(table.get_by_role("row").nth(index).locator("th, td")).to_have_text(row)

    def assert_scenario_table(self, page, panel, report, edition):
        table = panel.get_by_role("table", name="Scenario comparison", exact=True)
        if edition == "guide":
            expect(table).to_have_count(0)
            panel.get_by_text("Show exact comparison counts", exact=True).click()
        expect(table).to_be_visible()
        expect(table.get_by_role("row")).to_have_count(len(report["comparisons"]) + 1)
        for scenario in report["comparisons"]:
            label = scenario["label"]
            row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=label, exact=True))
            cells = row.get_by_role("cell")
            for index, key in enumerate(("scorable", "accepted", "correct")):
                expect(cells.nth(index)).to_have_text(f"{scenario[key]:,}")

    def assert_technical_metrics(self, page, panel, report):
        evidence, model = report["evidence"], report["model"]
        metrics = panel.get_by_role("table", name="Metric comparison", exact=True)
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

        sections = report["editions"]["technical"]["sections"]
        for section in sections:
            if "table" not in section or section["id"] in (FOLLOW_UP, EXTERNAL):
                continue
            comparison = panel.get_by_role("table", name=section["title"], exact=True)
            expected_rows = section["table"]["rows"]
            expect(comparison.get_by_role("columnheader")).to_have_text(section["table"]["columns"])
            expect(comparison.get_by_role("row")).to_have_count(len(expected_rows) + 1)
            for index, row in enumerate(expected_rows, 1):
                cells = comparison.get_by_role("row").nth(index).locator("th, td")
                expect(cells).to_have_text(list(map(str, row)))

    def assert_download(self, page, panel, family, edition):
        _, label = EDITIONS[edition]
        link = panel.get_by_role("link", name=label, exact=True)
        expect(panel.get_by_role("link", name=re.compile(r"^Download .* PDF$"))).to_have_count(1)
        href = link.get_attribute("href")
        filename = f"{family}-{edition}.pdf"
        self.assertEqual(urlsplit(href).path, f"/reports/{filename}")
        response = page.request.get(href)
        self.assertEqual(response.status, 200)
        self.assertEqual(response.headers["content-type"].split(";")[0], "application/pdf")
        with page.expect_download() as event:
            link.click()
        download = event.value
        self.assertIsNone(download.failure())
        self.assertEqual(download.suggested_filename, filename)
        payload = Path(download.path()).read_bytes()
        self.assertEqual(payload, response.body())
        self.assertTrue(payload.startswith(b"%PDF-"))
        self.assertTrue(payload.rstrip().endswith(b"%%EOF"))
        linked_data = page.request.get(f"/reports/{family}.json")
        self.assertEqual(linked_data.status, 200)
        subject = re.search(rb"/Subject[^\r\n]*source JSON SHA-256 ([0-9a-f]{64})", payload)
        self.assertIsNotNone(subject, "Missing report data digest in downloaded PDF metadata")
        self.assertEqual(subject.group(1), hashlib.sha256(linked_data.body()).hexdigest().encode("ascii"))
        return payload

    def test_all_six_editions_show_shared_metrics_and_download_their_pdfs(self):
        page = self.open_page()
        documents = set()
        for family in FAMILIES:
            for edition in EDITIONS:
                with self.subTest(family=family, edition=edition):
                    page.goto(report_url(family, edition))
                    report, panel = self.assert_report(page, family, edition)
                    self.assert_follow_up(page, panel, report, edition, FOLLOW_UP, "Linked-marker results")
                    if family == "olt":
                        self.assert_follow_up(page, panel, report, edition, EXTERNAL, "External engine results")
                    else:
                        expect(panel.get_by_role("link", name="External engine results", exact=True)).to_have_count(0)
                    if edition == "guide":
                        self.assert_guide_metrics(panel, report)
                    else:
                        self.assert_technical_metrics(page, panel, report)
                    self.assert_scenario_table(page, panel, report, edition)
                    documents.add(hashlib.sha256(self.assert_download(page, panel, family, edition)).hexdigest())
        self.assertEqual(len(documents), len(FAMILIES) * len(EDITIONS))

    def test_each_guide_keeps_the_accessible_family_pedigree(self):
        page = self.open_page()
        for family in FAMILIES:
            with self.subTest(family=family):
                page.goto(report_url(family, "guide"))
                report, _ = self.assert_report(page, family, "guide")
                main = page.get_by_role("main")
                pedigree = page.get_by_role("link", name="Pedigree", exact=True)
                pedigree.click()
                expect(main.get_by_role("heading", name="Family pedigree", exact=True)).to_be_visible()
                tree = main.get_by_role("region", name="Family tree canvas", exact=True)
                expect(tree).to_be_visible()
                main.get_by_role("button", name="Table", exact=True).click()
                target = next(person["label"] for person in report["pedigree"]["persons"]
                              if person["id"] == report["target_id"])
                main.get_by_role("region", name="Relationship table", exact=True).get_by_role("button", name=target, exact=True).first.click()
                target_name = target.rsplit(" (", maxsplit=1)[0]
                expect(main.get_by_role("heading", name=target_name, level=3, exact=True)).to_be_visible()
                if family == "olt":
                    self.assertEqual(target, "Elena Popescu (1932)")
                    expect(main.get_by_text("Born 1932", exact=True)).to_be_visible()
                main.get_by_role("button", name="Close").click()
                family_table = main.get_by_role("region", name="Relationship table", exact=True)
                expect(family_table.get_by_role("button", name=target, exact=True).first).to_be_visible()
                self.assertGreater(family_table.get_by_role("row").count(), 1)

    def test_olt_duplicate_names_are_distinguishable_by_year_and_id(self):
        page = self.open_page()
        page.goto(report_url("olt", "guide"))
        report, _ = self.assert_report(page, "olt")
        families_by_name = {}
        for person in report["pedigree"]["persons"]:
            name, _year = person["label"].rsplit(" (", maxsplit=1)
            families_by_name.setdefault(name, []).append(person)
        pair = next(people for people in families_by_name.values()
                    if len({person["label"] for person in people}) > 1)
        distinct = list({person["label"]: person for person in pair}.values())
        page.get_by_role("button", name="Find a person").click()
        for person in distinct[:2]:
            all_tab = page.get_by_role("tab", name=re.compile(r"^All people"))
            if all_tab.get_attribute("aria-selected") != "true":
                all_tab.click()
            search = page.get_by_role("searchbox", name="Search people by name or ID")
            search.fill(person["id"])
            results = page.get_by_role("list", name="Search results")
            profile = results.get_by_role("button", name=re.compile(rf"^{re.escape(person['label'])}(?: |$)"))
            profile.click()
            person_name, year_part = person["label"].rsplit(" (", maxsplit=1)
            expect(page.get_by_role("heading", name=person_name, level=3, exact=True)).to_be_visible()
            expect(page.get_by_text(f"Born {year_part.rstrip(')')}", exact=True)).to_be_visible()

    def test_previous_pdf_urls_still_serve_technical_reports(self):
        page = self.open_page()
        for family in ("wallachia", "transylvania"):
            with self.subTest(family=family):
                previous = page.request.get(f"/reports/{family}.pdf")
                technical = page.request.get(f"/reports/{family}-technical.pdf")
                self.assertEqual((previous.status, technical.status), (200, 200))
                self.assertEqual(previous.headers["content-type"].split(";")[0], "application/pdf")
                self.assertEqual(previous.body(), technical.body())

    def test_mobile_report_navigation_and_no_page_overflow(self):
        page = self.open_page(mobile=True)
        page.goto(report_url("olt", "guide"))
        report, panel = self.assert_report(page, "olt", "guide")
        expect(page.get_by_role("link", name=EDITIONS["guide"][1], exact=True)).to_be_in_viewport()
        self.checkpoint(page, "report-olt-guide-mobile.png")
        self.assert_follow_up(page, panel, report, "guide", EXTERNAL, "External engine results")
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)

        page.get_by_role("tab", name="Technical report", exact=True).tap()
        self.assert_report(page, "olt", "technical")
        expect(page.get_by_role("link", name=EDITIONS["technical"][1], exact=True)).to_be_visible()
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
        self.family_link(page, "wallachia", "technical").tap()
        wallachia, _ = self.assert_report(page, "wallachia", "technical")
        self.assertNotEqual(report["target_id"], wallachia["target_id"])
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)


if __name__ == "__main__":
    unittest.main()
