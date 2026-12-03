# Synthetic pedigree browser tests

The UI readability workflow runs on every push and pull request. Vite checks the shared type scale at development startup, during edits and before production builds. Run the source check with `pnpm --dir apps/web check:ui`. Run the rendered gate against the local app or production preview with `python -m unittest discover -s tests/web -p 'test_readability.py' -v`. It discovers studies from the report library and uses the checked-in synthetic demo pedigree. Chromium checks role sizes, transformed text, 200% browser font settings, the visible family at startup and the unobstructed area of each full-page tree. Negative fixtures verify that type and canvas regressions fail these checks.

The TypeScript AST guard also rejects font-size utilities in JSX strings/templates, static tinted pill utilities and nested bordered surfaces, including unimported feature files. The normal synthetic checks run it before the other test suites. Shared `Text`, `Surface` and `ActionTag` primitives live in `apps/web/src/ui.tsx`; their constrained APIs are checked by TypeScript acceptance/rejection fixtures. The app uses plain CSS, so the existing rem type roles enforce the floor without adding a Tailwind or Biome configuration.

The global browser audit checks all painted text nodes, inputs and pseudo-elements against both an absolute 14px minimum and the stronger existing semantic role floors. It also checks computed static pills and nested bordered content cards, covering CSS patterns that cannot be determined from a JSX class string. Form controls and independently positioned popovers keep their own interactive borders. `tree_geometry.js` checks the focal card against the visible canvas and detects overlapping cards. The suite covers every tree route on desktop and phone at 150% and 200% initial browser font size, live root-size changes, refitting after a change, and returning to readable cards. Negative fixtures demonstrate that small text, pill metadata, card nesting, card displacement and card overlap produce failures.

These Chromium tests cover PRO-6 (WP-01) web and API smoke checks and the bounded PRO-20 (WP-15) pedigree prototype. They exercise the read-only fixture workspace and the tree portion of T-031. Positive cases use the live web proxy and API, compare the response with the versioned fixture, and check the rendered browser interactions. The error, empty and malformed response cases intercept only the pedigree request. The recovery step after the simulated HTTP 503 uses the live API.

The research report tests cover the Wallachia, Transylvania and Olt guides and technical reports. They exercise homepage discovery, keyboard tab controls, technical deep links, family navigation, mobile layout and the relationship table. Each edition is checked against the live report data and downloads its own PDF. The two previous PDF URLs are checked against the corresponding technical editions. Run just these tests with `python -m unittest discover -s tests/web -p 'test_reports.py' -v`. The report JSON and PDF assets must be present in the running application. [Offline report checks](../reports/README.md)

The reconstruction browser tests submit real native jobs from all three report pages. They check completion, marker filtering, downloaded data, and reloading the same saved job. The request rejection test simulates a single service error and then retries with the actual worker. Set `DACIA_RECONSTRUCTION_BASE_URL=http://127.0.0.1:5173` to include them in the suite. [API checks and worker lifecycle test](../api_contract/README.md)

Start the synthetic development stack with `bash scripts/dev.sh`. From the repository root, install Playwright and Chromium and run the suite.

```sh
python3 -m venv /tmp/dacia-web-tests
source /tmp/dacia-web-tests/bin/activate
python -m pip install -r tests/web/requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests/web -v
```

`DACIA_WEB_BASE_URL` defaults to `http://127.0.0.1:5173`. Set `DACIA_CHROMIUM_EXECUTABLE` to use an existing Chromium binary. Set `DACIA_WEB_CHECKPOINTS` to a directory outside the repository to save the desktop and mobile screenshots.

```sh
DACIA_WEB_BASE_URL=http://127.0.0.1:5174 \
DACIA_CHROMIUM_EXECUTABLE=/usr/bin/chromium \
DACIA_WEB_CHECKPOINTS=/workspace/Project-Dacia-checkpoints \
python -m unittest discover -s tests/web -v
```
