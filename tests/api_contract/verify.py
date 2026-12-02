#!/usr/bin/env python3
"""Verify the provisional demo OpenAPI responses offline and against a running API."""

import argparse
import http.client
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
JSON_TYPE = "application/json"


def expected_responses():
    fixture = json.loads(subprocess.check_output([
        sys.executable, ROOT / "scripts/generate_synthetic_pedigree.py",
    ]))
    snapshot = json.loads((ROOT / "fixtures/synthetic/pedigree.json").read_text(encoding="utf-8"))
    if fixture != snapshot:
        raise ValueError("The checked-in synthetic fixture differs from the generator output")

    live = {"service": "project-dacia-api", "mode": "synthetic-development", "status": "ok"}
    unready = {**live, "status": "unavailable"}
    unavailable = {
        "code": "demo_pedigree_unavailable",
        "message": "The synthetic pedigree is unavailable.",
    }
    return {
        "/healthz": {200: live},
        "/api/healthz": {200: live},
        "/readyz": {200: live, 503: unready},
        "/api/readyz": {200: live, 503: unready},
        "/api/v1/demo/pedigree": {200: fixture, 503: unavailable},
    }


def validate_response(spec, path, method, status, payload):
    response = spec["paths"][path][method]["responses"][str(status)]
    if "$ref" in response:
        reference = response["$ref"].removeprefix("#/components/responses/")
        response = spec["components"]["responses"][reference]

    if method == "head":
        if "content" in response or payload is not None:
            raise ValueError(f"HEAD {path} must have an empty body")
        return

    schema = response["content"][JSON_TYPE]["schema"]
    root_schema = {"components": spec["components"], "allOf": [schema]}
    Draft202012Validator(root_schema).validate(payload)


def validate_contract(spec, expected):
    for schema in spec["components"]["schemas"].values():
        Draft202012Validator.check_schema(schema)

    if set(spec["paths"]) != expected.keys():
        raise ValueError("The contract paths differ from the demo routes")
    for path, responses in expected.items():
        operations = spec["paths"][path]
        if set(operations) != {"get", "head"}:
            raise ValueError(f"Unexpected methods for {path}")
        for method, operation in operations.items():
            if set(operation["responses"]) != {str(status) for status in responses}:
                raise ValueError(f"Unexpected response status for {method.upper()} {path}")
            for status, payload in responses.items():
                validate_response(spec, path, method, status, payload if method == "get" else None)


def validate_live(spec, expected, base_url, unavailable):
    origin = urlsplit(base_url)
    if (origin.scheme not in {"http", "https"} or not origin.hostname
            or origin.path not in {"", "/"} or origin.query or origin.fragment or origin.username):
        raise ValueError("Supply an HTTP API origin such as http://127.0.0.1:8100")

    connection_type = http.client.HTTPSConnection if origin.scheme == "https" else http.client.HTTPConnection
    connection = connection_type(origin.hostname, origin.port, timeout=5)
    try:
        for path, responses in expected.items():
            expected_status = 503 if unavailable and 503 in responses else 200
            for method in ("get", "head"):
                request = f"{method.upper()} {path}"
                connection.request(method.upper(), path, headers={"Accept": JSON_TYPE})
                result = connection.getresponse()
                body = result.read()
                if result.status != expected_status:
                    raise ValueError(f"{request} returned {result.status}, expected {expected_status}")
                if method == "get":
                    if result.headers.get_content_type() != JSON_TYPE:
                        raise ValueError(f"{request} returned an unexpected content type")
                    payload = json.loads(body)
                    if payload != responses[result.status]:
                        raise ValueError(f"{request} returned an unexpected payload")
                else:
                    if body:
                        raise ValueError(f"{request} returned a response body")
                    payload = None
                validate_response(spec, path, method, result.status, payload)
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", help="Origin of a running API with PostgreSQL ready")
    parser.add_argument("--unavailable-base-url", help="Origin of a running API with the demo row unavailable")
    args = parser.parse_args()

    spec = json.loads((ROOT / "api/demo.openapi.json").read_text(encoding="utf-8"))
    expected = expected_responses()
    validate_contract(spec, expected)
    print("Offline contract and generated fixture checks passed")
    if args.base_url:
        validate_live(spec, expected, args.base_url, unavailable=False)
        print("Live healthy API contract checks passed")
    if args.unavailable_base_url:
        validate_live(spec, expected, args.unavailable_base_url, unavailable=True)
        print("Live unavailable API contract checks passed")


if __name__ == "__main__":
    main()
