# Synthetic pedigree browser tests

These Chromium tests cover PRO-6 (WP-01) web and API smoke checks and the bounded PRO-20 (WP-15) pedigree prototype. They exercise the read-only fixture workspace and the tree portion of T-031. Positive cases use the live web proxy and API, compare the response with the versioned fixture, and check the rendered browser interactions. The error, empty and malformed response cases intercept only the pedigree request. The recovery step after the simulated HTTP 503 uses the live API.

The research report tests also exercise homepage discovery by keyboard, navigation between families, the pedigree's relationship table, and the metric values and denominators rendered from live report data. They verify that Chromium downloads the actual PDF document and compare its bytes with the direct PDF response. Run just these tests with `python -m unittest discover -s tests/web -p 'test_reports.py' -v`. Both report JSON and PDF assets must be present. [Offline report checks](../reports/README.md)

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
