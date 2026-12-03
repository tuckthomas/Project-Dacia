# Synthetic demo API contract checks

Install the test dependency and run the verifier from the repository root. The offline check validates every declared response against its schema, using the generated fixture for the pedigree response and representative bodies for liveness, readiness and errors. [Provisional OpenAPI contract](../../api/demo.openapi.json)

```sh
python3 -m pip install -r tests/api_contract/requirements.txt
python3 tests/api_contract/verify.py
```

With the Compose stack running, verify the HTTP responses directly from the API.

```sh
python3 tests/api_contract/verify.py --base-url http://127.0.0.1:8100
```

Supply `--unavailable-base-url` for a separate disposable API instance whose database or demo row is unavailable. Its liveness checks must still succeed, and its readiness and pedigree checks must return `503`. The verifier only uses `GET` and `HEAD` requests.

## Live synthetic reconstruction contract

The reconstruction verifier uses the same dependency. It submits native jobs for Wallachia, Transylvania and Olt and independently calculates every feasible target genotype from the selected synthetic assays and supported pedigree relationships. It checks status, input provenance, immutable results, request validation, and discovery of the optional Olt AlphaPeel method. Set the URL to a local stack with its database and worker running. [Reconstruction OpenAPI contract](../../api/reconstructions.openapi.json)

```sh
DACIA_RECONSTRUCTION_BASE_URL=http://127.0.0.1:5173 \
python3 -B -m unittest discover -s tests/api_contract -p 'test_reconstructions.py' -v
```

On an exclusively reserved local Compose stack, add `DACIA_TEST_DISPOSABLE_WORKER=1` to stop and restart that stack's worker during a test. Two jobs must remain queued with the worker stopped. The verifier checks that one can be cancelled before it starts and that the other completes on its first attempt after the worker restarts. It also checks that duplicate active submissions return the same job ID. The browser integration tests use the same URL variable. [Browser tests](../web/README.md) · [Read overlap benchmark](../../benchmarks/README.md)

Set `DACIA_TEST_LINKED_RESULT_ID` to the ID of a completed optional Olt linked job. The verifier will check all 2,464 posterior triplets against the separate frozen experiment and rescore the 2,458 eligible target positions.

On an exclusively reserved Compose stack with the optional method enabled, `DACIA_TEST_LINKED_WORKER_KILL=1` kills the worker after a linked job enters its first running attempt and starts the same worker again. The test checks that the interrupted attempt never exposes a result and that the same job publishes after lease expiry on its second attempt.
