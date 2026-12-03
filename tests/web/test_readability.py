"""Permanent source-independent checks against the rendered synthetic UI."""
import json
import os
from pathlib import Path
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


HERE = Path(__file__).resolve().parent
AUDIT = (HERE / "readability.js").read_text(encoding="utf-8")
GEOMETRY = (HERE / "tree_geometry.js").read_text(encoding="utf-8")
FIXTURE = json.loads((HERE.parents[1] / "fixtures/synthetic/pedigree.json").read_text(encoding="utf-8"))
SCREENS = ((1440, 900), (1280, 720), (1024, 768), (768, 1024), (320, 568), (390, 844))


class ReadableWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        driver = sync_playwright().start()
        cls.addClassCleanup(driver.stop)
        cls.browser = driver.chromium.launch(executable_path=os.environ.get("DACIA_CHROMIUM_EXECUTABLE"))
        cls.addClassCleanup(cls.browser.close)

    def page(self, width, height):
        page = self.browser.new_page(
            base_url=os.environ.get("DACIA_WEB_BASE_URL", "http://127.0.0.1:5173"),
            viewport={"width": width, "height": height},
        )
        # This gate also runs against the production bundle without a database.
        page.route("**/api/v1/demo/pedigree", lambda route: route.fulfill(json=FIXTURE))
        self.addCleanup(page.close)
        return page

    def assert_readable(self, page):
        self.assertEqual(page.evaluate(AUDIT), [], page.url)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), page.viewport_size["width"] + 1, page.url)

    def assert_tree_geometry(self, page):
        # ResizeObserver and React must finish measuring and recentering first.
        page.wait_for_function("() => (" + GEOMETRY + ")().length === 0")
        self.assertEqual(page.evaluate(GEOMETRY), [], page.url)

    def test_tree_geometry_with_large_initial_browser_fonts(self):
        for width, height in (SCREENS[0], SCREENS[-1]):
            page = self.page(width, height)
            families = self.catalog(page)
            cdp = page.context.new_cdp_session(page)
            for pixels in (24, 32):
                cdp.send("Page.setFontSizes", {"fontSizes": {"standard": pixels}})
                for route in ("/", *(f"/trees/{family}" for family in families)):
                    with self.subTest(route=route, pixels=pixels, width=width):
                        page.goto(route)
                        expect(page.locator(".node-name").first).to_be_attached()
                        self.assert_tree_geometry(page)
                        self.assert_readable(page)

    def test_live_font_changes_preserve_focal_card_and_sibling_spacing(self):
        for width, height in (SCREENS[0], SCREENS[-1]):
            page = self.page(width, height)
            for route in ("/", *(f"/trees/{family}" for family in self.catalog(page))):
                page.goto(route)
                expect(page.locator(".node-name").first).to_be_attached()
                # Clicking a card changes selection without a directory reveal.
                # Reflow must preserve this person instead of the original focus.
                cards = page.locator('.profile-node')
                cards.last.click()
                page.get_by_role('button', name='Close panel').click()
                for pixels in (24, 32, 16):
                    with self.subTest(route=route, pixels=pixels, width=width):
                        page.evaluate("size => document.documentElement.style.fontSize = `${size}px`", pixels)
                        self.assert_tree_geometry(page)
                        self.assert_readable(page)
                page.get_by_role("button", name="Fit tree").click()
                page.evaluate("document.documentElement.style.fontSize = '32px'")
                markers = page.locator(".overview-marker")
                expect(markers.first).to_be_attached()
                page.wait_for_function("""() => {
                  const canvas = document.querySelector('.tree-viewport').getBoundingClientRect();
                  return [...document.querySelectorAll('.overview-marker')].every(node => {
                    const b=node.getBoundingClientRect();
                    return b.left>=canvas.left-1 && b.right<=canvas.right+1 && b.top>=canvas.top-1 && b.bottom<=canvas.bottom+1;
                  });
                }""")
                page.get_by_role("button", name="Actual size", exact=True).click()
                self.assert_tree_geometry(page)

    def test_visible_text_and_forbidden_card_patterns_really_fail(self):
        page = self.page(*SCREENS[0])
        page.goto('/reports')
        expect(page.get_by_role('heading', name='Research reports')).to_be_visible()
        self.assert_readable(page)
        page.evaluate("""() => {
          const valid = document.createElement('section');
          valid.innerHTML = '<p class="ui-text" data-variant="label">Supporting label</p>' +
            '<span class="ui-text" data-variant="body">Body</span><span class="ui-text" data-variant="mono">Code</span>' +
            '<h2 class="ui-text" data-variant="heading">Heading</h2>';
          document.body.prepend(valid);
        }""")
        self.assert_readable(page)
        page.evaluate("""() => {
          const fixture = document.createElement('section');
          fixture.id = 'ui-negative-fixture';
          fixture.innerHTML = '<p>Tiny paragraph</p><span>Tiny span</span><label>Tiny label</label><button>Tiny button</button>' +
            '<table><thead><tr><th>Tiny heading</th></tr></thead><tbody><tr><td>Tiny value</td></tr></tbody></table>' +
            '<output class="future-pill">Static metadata</output><div class="future-card"><div class="future-card" role="group">Nested</div></div>' +
            '<span class="ui-text future-body" data-variant="body">Body role</span>';
          document.body.prepend(fixture);
        }""")
        page.add_style_tag(content="""
          #ui-negative-fixture :is(p,span,label,button,td,th) {font-size:12px}
          .future-pill {display:inline-block;border-radius:9999px;background:#e5f0e8;padding:.3rem .8rem}
          .future-card {border:1px solid #718b7c;padding:1rem}
          #ui-negative-fixture .future-body {font-size:var(--text-note)}
        """)
        issues = page.evaluate(AUDIT)
        for tag in ('p.', 'span.', 'label.', 'button.', 'td.', 'th.'):
            self.assertTrue(any(issue.startswith(tag) and '12.0px' in issue for issue in issues), issues)
        self.assertTrue(any('decorative static pill' in issue for issue in issues), issues)
        self.assertTrue(any('nested bordered card' in issue for issue in issues), issues)
        self.assertTrue(any('future-body' in issue and '18.0px' in issue for issue in issues), issues)

    def test_tree_geometry_audit_rejects_displacement_and_overlaps(self):
        page = self.page(*SCREENS[0])
        page.goto('/')
        expect(page.locator('.node-name').first).to_be_attached()
        self.assert_tree_geometry(page)
        page.evaluate("""() => {
          const nodes=document.querySelectorAll('[data-person]');
          nodes[1].style.left=nodes[0].style.left;
          nodes[1].style.top=nodes[0].style.top;
          document.querySelector('.profile-node[aria-pressed="true"]').style.transform='translateX(10000px)';
        }""")
        issues = page.evaluate(GEOMETRY)
        self.assertIn('Focal card outside visible canvas', issues)
        self.assertTrue(any('Overlapping cards' in issue for issue in issues), issues)

    def catalog(self, page):
        page.goto("/reports")
        cards = page.locator(".report-card")
        expect(cards.first).to_be_visible()
        links = cards.locator("a[href]").evaluate_all("links => links.map(a => a.pathname)")
        families = {urlsplit(url).path.split("/")[-1] for url in links if url.startswith("/reports/")}
        self.assertTrue(families)
        self.assertEqual({"/trees/" + family for family in families}, {url for url in links if url.startswith("/trees/")})
        self.assertEqual(families, {p.stem for p in (HERE.parents[1] / "apps/web/public/reports").glob("*.json")
                                    if "pedigree" in json.loads(p.read_text(encoding="utf-8"))})
        return sorted(families)

    def assert_canvas_space(self, page):
        canvas = page.get_by_role("region", name="Family tree canvas")
        expect(canvas).to_be_visible()
        box = canvas.bounding_box()
        width, height = page.viewport_size["width"], page.viewport_size["height"]
        visible_width = min(width, box["x"] + box["width"]) - max(0, box["x"])
        visible_height = min(height, box["y"] + box["height"]) - max(0, box["y"])
        self.assertGreaterEqual(visible_width, width * .95, page.url)
        self.assertGreaterEqual(visible_height, height * (.75 if width < 900 else .80), page.url)
        # A permanent sidebar or overlay can obscure a nominally full-size canvas.
        self.assertTrue(canvas.evaluate("""canvas => {
          const b = canvas.getBoundingClientRect();
          return [.08, .5, .92].every(x => [.25, .5, .75].every(y =>
            canvas.contains(document.elementFromPoint(b.x+b.width*x, b.y+b.height*y))));
        }"""), page.url)

    def test_all_tree_routes_and_screen_sizes(self):
        for width, height in SCREENS:
            page = self.page(width, height)
            for route in ("/", *(f"/trees/{family}" for family in self.catalog(page))):
                with self.subTest(route=route, width=width):
                    page.goto(route)
                    self.assert_canvas_space(page)
                    canvas = page.get_by_role("region", name="Family tree canvas")
                    first_name = canvas.locator(".node-name").first
                    expect(first_name).to_be_attached()
                    self.assertGreaterEqual(first_name.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)"), 20)
                    self.assert_readable(page)
                    page.get_by_role("button", name="Fit tree").click()
                    self.assert_readable(page)
                    navigator = canvas.get_by_role("button", name="Explore this area at actual size")
                    if navigator.is_visible():
                        self.assertGreaterEqual(navigator.bounding_box()["height"], 44)
                        expect(canvas.locator(".profile-node")).to_have_count(0)
                        navigator.click()
                        expect(canvas.locator(".node-name").first).to_be_attached()
                    page.get_by_role("button", name="Find a person").click()
                    expect(page.get_by_role("searchbox")).to_be_focused()
                    self.assert_readable(page)
                    page.keyboard.press("Escape")
                    expect(page.get_by_role("button", name="Find a person")).to_be_focused()

    def test_focal_family_has_direct_relatives_in_the_initial_phone_view(self):
        page = self.page(390, 844)
        page.goto("/trees/olt")
        expect(page.locator(".node-name").first).to_be_attached()
        report = page.request.get("/reports/olt.json").json()
        target = report["target_id"]
        edges = report["pedigree"]["relationships"]
        parents = {e["parent_id"] for e in edges if e["child_id"] == target}
        children = {e["child_id"] for e in edges if e["parent_id"] == target}
        visible = set(page.locator(".tree-viewport").evaluate("""canvas=>{
          const box=canvas.getBoundingClientRect();
          return [...canvas.querySelectorAll('[data-person]')].filter(node=>{
            const b=node.getBoundingClientRect();
            return Math.min(b.right,box.right)-Math.max(b.left,box.left) > b.width*.35 &&
                   Math.min(b.bottom,box.bottom)-Math.max(b.top,box.top) > b.height*.7;
          }).map(node=>node.dataset.person);
        }"""))
        self.assertIn(target, visible)
        self.assertTrue(parents)
        self.assertTrue(parents <= visible, "A parent is outside the initial focal family view")
        self.assertTrue(visible & children, "No child visible near the focal person")

    def test_report_text_and_larger_browser_fonts(self):
        for width, height in (SCREENS[0], SCREENS[-1]):
            page = self.page(width, height)
            page.goto("/reports")
            expect(page.get_by_role("heading", name="Research reports")).to_be_visible()
            self.assert_readable(page)
            for family in self.catalog(page):
                for view in ("guide", "technical"):
                    with self.subTest(family=family, view=view, width=width):
                        page.goto(f"/reports/{family}?view={view}")
                        expect(page.get_by_role("tabpanel")).to_be_visible()
                        self.assert_readable(page)
            page.goto("/trees/olt")
            expect(page.locator(".node-name").first).to_be_attached()
            page.add_style_tag(content=":root {font-size:125%}")
            self.assert_readable(page)
            self.assertGreaterEqual(page.locator(".node-name").first.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)"), 25)

    def test_primary_navigation_destinations_are_readable(self):
        for width, height in (SCREENS[0], SCREENS[-1]):
            page = self.page(width, height)
            page.goto("/reports")
            destinations = page.get_by_role("navigation", name="Main navigation").locator("a[href]").evaluate_all(
                "links => [...new Set(links.filter(a=>a.origin===location.origin).map(a=>a.pathname))]"
            )
            self.assertTrue(destinations)
            for path in destinations:
                with self.subTest(path=path, width=width):
                    page.goto(path, wait_until="networkidle")
                    expect(page.get_by_role("main").get_by_role("heading", level=1)).to_be_visible()
                    self.assert_readable(page)

    def test_double_browser_font_size_reflows_and_preserves_navigation(self):
        page = self.page(390, 844)
        cdp = page.context.new_cdp_session(page)
        cdp.send("Page.setFontSizes", {"fontSizes": {"standard": 32}})
        for path in ("/trees/olt", "/reports/olt?view=technical"):
            page.goto(path)
            expect(page.locator(".node-name").first).to_be_attached()
            self.assertEqual(page.evaluate("getComputedStyle(document.documentElement).fontSize"), "32px")
            self.assert_readable(page)
            if path.startswith("/trees/"):
                options = page.get_by_role("button", name="Tree options")
                options.click()
                page.get_by_role("button", name="Table", exact=True).press("Enter")
                expect(options).to_be_focused()
            else:
                page.get_by_role("link", name="Explore family tree").click()
                page.get_by_role("button", name="Tree options").click()
                page.get_by_role("link", name="Read study").click()
                expect(page.get_by_role("tab", name="Technical report")).to_have_attribute("aria-selected", "true")

    def test_regressions_really_fail(self):
        page = self.page(*SCREENS[0])
        page.goto("/")
        self.assert_canvas_space(page)
        page.add_style_tag(content=".node-name {transform: scale(.5)}")
        self.assertTrue(any("node-name" in issue for issue in page.evaluate(AUDIT)))
        page.get_by_role("button", name="Find a person").click()
        page.evaluate("""() => {
          const button = document.querySelector('.find-person');
          const span = document.createElement('span');
          span.className = 'future-action-label';
          span.textContent = button.textContent;
          button.replaceChildren(span);
          const paragraph = document.createElement('p');
          paragraph.className = 'future-prose';
          paragraph.textContent = 'Synthetic test paragraph';
          document.body.append(paragraph);
        }""")
        page.add_style_tag(content=".find-person, .search-field input, .future-prose {font-size:var(--text-note)}")
        problems = page.evaluate(AUDIT)
        self.assertTrue(any("future-action-label" in issue for issue in problems))
        self.assertTrue(any("future-prose" in issue for issue in problems))
        self.assertTrue(any("input" in issue for issue in problems))
        page.get_by_role("button", name="Close panel").click()
        page.add_style_tag(content=".tree-page .tree-viewport {flex:none;width:55vw;height:32vh}")
        with self.assertRaises(AssertionError):
            self.assert_canvas_space(page)
