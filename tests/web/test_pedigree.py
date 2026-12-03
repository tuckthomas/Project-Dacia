"""Exercise the synthetic pedigree in Chromium through the running web and API services."""

import json
import os
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


BASE_URL = os.environ.get("DACIA_WEB_BASE_URL", "http://127.0.0.1:5173")
PEDIGREE_PATH = "/api/v1/demo/pedigree"
FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures/synthetic/pedigree.json"
CHECKPOINTS = os.environ.get("DACIA_WEB_CHECKPOINTS")


class PedigreeBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=os.environ.get("DACIA_CHROMIUM_EXECUTABLE"),
        )
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.errors = []

    def open_page(self, *, mobile=False):
        viewport = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 1000}
        context = self.browser.new_context(
            base_url=BASE_URL,
            viewport=viewport,
            is_mobile=mobile,
            has_touch=mobile,
            color_scheme="light",
        )
        self.addCleanup(context.close)
        self.page = context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.canvas = self.page.get_by_role("region", name="Family tree canvas")
        self.search = self.page.get_by_role("searchbox", name="Search people by name or ID")

    def tearDown(self):
        self.assertEqual(self.errors, [], "Unexpected browser JavaScript errors")

    def open_workspace(self, *, mobile=False):
        self.open_page(mobile=mobile)
        with self.page.expect_response(self.is_pedigree_response) as event:
            response = self.page.goto("/")
            self.assertTrue(response and response.ok)
        self.assert_live_pedigree(event.value)
        expect(self.page.get_by_role("heading", name="Family tree", exact=True)).to_be_visible()
        expect(self.canvas).to_be_visible()

    @staticmethod
    def is_pedigree_response(response):
        return urlsplit(response.url).path == PEDIGREE_PATH and response.request.method == "GET"

    def assert_live_pedigree(self, response):
        self.assertEqual(response.status, 200)
        self.assertEqual(response.json(), self.fixture)

    def checkpoint(self, filename):
        if CHECKPOINTS:
            directory = Path(CHECKPOINTS)
            directory.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=directory / filename, full_page=True, animations="disabled")

    def tab_to(self, locator, limit=55):
        for _ in range(limit):
            if locator.evaluate("element => element === document.activeElement"):
                return
            self.page.keyboard.press("Tab")
        expect(locator).to_be_focused()

    def zoom_percentage(self):
        return int(self.page.get_by_label("Zoom level").inner_text().removesuffix("%"))

    def assert_fitted(self):
        dimensions = self.canvas.evaluate("""element => ({
            width: element.clientWidth,
            height: element.clientHeight,
            chartWidth: element.scrollWidth,
            chartHeight: element.scrollHeight
        })""")
        self.assertLessEqual(dimensions["chartWidth"], dimensions["width"])
        self.assertLessEqual(dimensions["chartHeight"], dimensions["height"])

    def test_live_fixture_and_branch_navigation(self):
        self.open_workspace()
        ready = self.page.request.get("/api/readyz")
        self.assertEqual(ready.status, 200)
        self.assertEqual(ready.json()["mode"], "synthetic-development")
        expect(self.page.get_by_text("Synthetic preview", exact=True)).to_be_visible()
        expect(self.canvas.locator("[data-person]")).to_have_count(len(self.fixture["persons"]))
        self.page.get_by_role("button", name="Find a person").click()
        expect(self.page.get_by_text("Read-only workspace", exact=True)).to_be_visible()
        expect(self.page.get_by_role("heading", name="Laurel Vale", level=3)).to_be_visible()
        expect(self.page.get_by_role("list", name="All profiles").get_by_role("listitem")).to_have_count(24)
        self.page.get_by_role("button", name="Close panel").click()
        self.page.get_by_role("combobox", name="Tree coverage").select_option("branch")
        self.checkpoint("pedigree-desktop.png")

        children = [person for person in self.fixture["persons"] if person["id"].startswith("synthetic-child-")]
        self.assertEqual(len(children), 11)
        for person in children:
            label = person["label"]
            self.canvas.get_by_role("button", name=label, exact=True).click()
            expect(self.page.get_by_role("heading", name=label, level=3)).to_be_visible()
            self.page.get_by_role("button", name="Close panel").click()

        expect(self.canvas.get_by_role("button", name="Flint Reed", exact=True)).to_have_count(0)
        self.canvas.get_by_role("button", name="Expand children of Rowan Reed", exact=True).click()
        collapse = self.canvas.get_by_role("button", name="Collapse children of Rowan Reed", exact=True)
        expect(collapse).to_have_attribute("aria-expanded", "true")
        self.canvas.get_by_role("button", name="Flint Reed", exact=True).click()
        expect(self.page.get_by_role("heading", name="Flint Reed", level=3)).to_be_visible()
        parent = self.page.get_by_role("region", name="Flint Reed").get_by_role("button", name="Rowan Reed Biological")
        parent.click()
        expect(self.page.get_by_role("heading", name="Rowan Reed", level=3)).to_be_visible()
        self.page.get_by_role("button", name="Close panel").click()
        collapse.click()
        expect(self.canvas.get_by_role("button", name="Flint Reed", exact=True)).to_have_count(0)
        expect(self.canvas.get_by_role("button", name="Expand children of Rowan Reed", exact=True)).to_have_attribute("aria-expanded", "false")
        expect(self.canvas.get_by_role("button", name=re.compile(r"children of Hollis Reed"))).to_have_count(0)

    def test_search_and_refocus(self):
        self.open_workspace()
        self.page.get_by_role("button", name="Find a person").click()
        self.search.fill("  fErN VaLe  ")
        search_results = self.page.get_by_role("list", name="Search results")
        expect(search_results.get_by_role("listitem")).to_have_count(1)
        expect(search_results.get_by_role("button", name=re.compile(r"Fern Vale"))).to_be_visible()
        self.search.press("Enter")
        expect(self.page.get_by_role("heading", name="Fern Vale", level=3)).to_be_visible()
        expect(self.canvas.get_by_role("button", name="Fern Vale", exact=True)).to_have_attribute("aria-pressed", "true")

        self.search.fill("SYNTHETIC-CHILD-11")
        search_results.get_by_role("button", name=re.compile(r"Hollis Reed")).click()
        expect(self.page.get_by_role("heading", name="Hollis Reed", level=3)).to_be_visible()

        self.search.fill("profile-does-not-exist")
        expect(self.page.get_by_text("No matching profiles", exact=True)).to_be_visible()
        self.page.get_by_role("button", name="Clear search").click()
        expect(self.search).to_be_focused()
        expect(self.search).to_have_value("")
        expect(self.page.get_by_role("list", name="All profiles").get_by_role("listitem")).to_have_count(24)

    def test_zoom_and_mouse_pan(self):
        self.open_workspace()
        initial_zoom = self.zoom_percentage()
        self.page.get_by_role("button", name="Zoom in").click()
        self.assertGreater(self.zoom_percentage(), initial_zoom)
        self.page.get_by_role("button", name="Zoom out").click()
        self.assertEqual(self.zoom_percentage(), initial_zoom)

        before = self.canvas.evaluate("element => element.scrollLeft")
        bounds = self.canvas.bounding_box()
        self.assertIsNotNone(bounds)
        x = bounds["x"] + bounds["width"] / 2
        y = bounds["y"] + 10
        self.page.mouse.move(x, y)
        self.page.mouse.down()
        self.page.mouse.move(x - 100, y, steps=5)
        self.page.mouse.up()
        self.assertGreater(self.canvas.evaluate("element => element.scrollLeft"), before)

        self.page.get_by_role("button", name="Fit tree").click()
        self.assertLess(self.zoom_percentage(), initial_zoom)
        self.assert_fitted()

    def test_keyboard_navigation_and_relationship_table(self):
        self.open_workspace()
        self.page.keyboard.press("Tab")
        expect(self.page.get_by_role("link", name="Skip to content")).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.page.get_by_role("main")).to_be_focused()

        table_button = self.page.get_by_role("button", name="Table", exact=True)
        self.tab_to(table_button)
        self.page.keyboard.press("Enter")
        expect(table_button).to_have_attribute("aria-pressed", "true")
        table = self.page.get_by_role("table", name="Parent–child relationships in the synthetic pedigree")
        expect(table.get_by_role("columnheader")).to_have_text(["Parent", "Child", "Type"])
        expect(table.get_by_role("row")).to_have_count(len(self.fixture["relationships"]) + 1)
        row = table.get_by_role("row", name="Aster Vale Laurel Vale Biological")
        aster = row.get_by_role("button", name="Aster Vale")
        self.tab_to(aster)
        self.page.keyboard.press("Enter")
        expect(self.page.get_by_role("heading", name="Aster Vale", level=3)).to_be_visible()
        expect(aster).to_have_attribute("aria-pressed", "true")

        focus_tree = self.page.get_by_role("button", name="Focus tree on Aster Vale")
        self.tab_to(focus_tree, limit=110)
        self.page.keyboard.press("Enter")
        expect(self.page.get_by_role("heading", name="Family tree", exact=True)).to_be_focused()
        expect(self.canvas.get_by_role("button", name="Aster Vale", exact=True)).to_have_attribute("aria-pressed", "true")
        branch = self.canvas.get_by_role("button", name="Collapse children of Aster Vale", exact=True)
        self.tab_to(branch)
        self.page.keyboard.press("Enter")
        expect(self.canvas.get_by_role("button", name="Expand children of Aster Vale", exact=True)).to_have_attribute("aria-expanded", "false")

    def test_mobile_touch_and_full_view(self):
        self.open_workspace(mobile=True)
        self.checkpoint("pedigree-mobile.png")
        fit = self.page.get_by_role("button", name="Fit tree")
        fit.tap()
        self.assert_fitted()
        fitted_zoom = self.zoom_percentage()
        self.page.get_by_role("button", name="Zoom in").tap()
        self.assertGreater(self.zoom_percentage(), fitted_zoom)
        self.page.get_by_role("button", name="Zoom out").tap()
        self.assertEqual(self.zoom_percentage(), fitted_zoom)

        self.page.get_by_role("button", name="Find a person").tap()
        expect(self.search).to_be_focused()
        self.search.fill("Rowan Reed")
        results = self.page.get_by_role("list", name="Search results")
        results.get_by_role("button", name=re.compile(r"Rowan Reed")).tap()
        expect(self.page.get_by_role("heading", name="Rowan Reed", level=3)).to_be_visible()

        self.page.get_by_role("button", name="Close panel").tap()
        self.page.get_by_role("button", name="Tree options").tap()
        self.page.get_by_role("button", name="Table", exact=True).tap()
        table = self.page.get_by_role("table")
        expect(table.get_by_role("row")).to_have_count(5)
        expect(table.get_by_role("row", name="Rowan Reed Flint Reed Biological")).to_be_visible()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth === window.innerWidth"))

    def test_api_error_then_retry_against_live_backend(self):
        self.open_page()
        pattern = f"**{PEDIGREE_PATH}"
        self.page.route(pattern, lambda route: route.fulfill(
            status=503,
            json={"code": "demo_pedigree_unavailable"},
        ))
        self.page.goto("/")
        expect(self.page.get_by_role("alert").get_by_role("heading", name="Couldn’t load the pedigree")).to_be_visible()
        expect(self.canvas).to_have_count(0)
        self.page.unroute(pattern)
        with self.page.expect_response(self.is_pedigree_response) as event:
            self.page.get_by_role("button", name="Try again").click()
        self.assert_live_pedigree(event.value)
        expect(self.canvas).to_be_visible()
        expect(self.page.get_by_role("alert")).to_have_count(0)

    def test_empty_synthetic_pedigree(self):
        self.open_page()
        self.page.route(f"**{PEDIGREE_PATH}", lambda route: route.fulfill(json={
            "synthetic": True,
            "schema": self.fixture["schema"],
            "persons": [],
            "relationships": [],
        }))
        self.page.goto("/")
        expect(self.page.get_by_role("heading", name="This pedigree is empty")).to_be_visible()
        expect(self.canvas).to_have_count(0)
        expect(self.page.get_by_role("alert")).to_have_count(0)

    def test_unexpected_payload_fails_safely(self):
        self.open_page()
        self.page.route(f"**{PEDIGREE_PATH}", lambda route: route.fulfill(json={"synthetic": False}))
        self.page.goto("/")
        expect(self.page.get_by_role("alert").get_by_role("heading", name="Couldn’t load the pedigree")).to_be_visible()
        expect(self.canvas).to_have_count(0)


if __name__ == "__main__":
    unittest.main()
