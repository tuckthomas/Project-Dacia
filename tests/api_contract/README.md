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
