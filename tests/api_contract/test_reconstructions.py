"""Exercise the live synthetic reconstruction API and independently verify its calls."""

from collections import Counter
import csv
from decimal import Decimal
import gzip
import json
import os
import subprocess
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from jsonschema import Draft202012Validator

from reconstruction_oracle import FAMILIES, MODEL, ROOT, compare_result, expected_result, feasible, present_calls


BASE = "/api/v1/reconstructions"
ORIGIN = os.environ.get("DACIA_RECONSTRUCTION_BASE_URL")
CONTRACT = json.loads((ROOT / "api" / "reconstructions.openapi.json").read_bytes())
TERMINAL = {"succeeded", "failed", "cancelled"}
JSON_TYPE = "application/json"
LINKED_JOB = os.environ.get("DACIA_TEST_LINKED_RESULT_ID")


def exchange(method, path, *, data=None, headers=None):
    headers = {"Accept": JSON_TYPE, **(headers or {})}
    request = Request(f"{ORIGIN.rstrip('/')}{path}", data, headers, method=method)
    try:
        response = urlopen(request, timeout=10)
    except HTTPError as error:
        response = error
    with response:
        body = response.read()
        if response.headers.get_content_type() != JSON_TYPE:
            raise ValueError(f"{method} {path} returned {response.status} with a non-JSON body: {body[:150]!r}")
        return response.status, response.headers, json.loads(body)


class ReconstructionContractTests(unittest.TestCase):
    def test_openapi_schemas_are_valid_json_schemas(self):
        for name, schema in CONTRACT["components"]["schemas"].items():
            with self.subTest(name=name):
                Draft202012Validator.check_schema(schema)

    def test_independent_oracle_distinguishes_partial_evidence_and_conflict(self):
        inputs = [({0, 1, 2}, {2}, {1}), ({0, 1, 2}, {0}, {2})]
        expected = [([0, 1], ("one_copy", ["A"])), ([], ("conflict", []))]
        for domains, (permitted, call) in zip(inputs, expected, strict=True):
            options = [genotype for genotype in range(3)
                       if feasible([{genotype}, *domains[1:]], [((0, 1, 2), MODEL)])]
            self.assertEqual(options, permitted)
            self.assertEqual(present_calls(options, "A", "C"), call)


@unittest.skipUnless(ORIGIN, "Set DACIA_RECONSTRUCTION_BASE_URL to opt in to live synthetic jobs")
class ReconstructionApiTests(unittest.TestCase):
    def call(self, method, route, status, *, payload=None, data=None, headers=None, path=None):
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers = {"Content-Type": JSON_TYPE, **(headers or {})}
        actual_status, response_headers, body = exchange(method, route, data=data, headers=headers)
        self.assertEqual(actual_status, status, (method, route, str(body)[:400]))
        self.assertEqual(response_headers["Cache-Control"], "no-store")
        if status == 202:
            self.assertEqual(response_headers["Location"], f"{BASE}/{body['id']}")
        declared = CONTRACT["paths"][path or route][method.lower()]["responses"][str(status)]
        if "$ref" in declared:
            name = declared["$ref"].rsplit("/", 1)[-1]
            declared = CONTRACT["components"]["responses"][name]
        schema = declared["content"][JSON_TYPE]["schema"]
        Draft202012Validator({"components": CONTRACT["components"], "allOf": [schema]}).validate(body)
        return body

    def enqueue(self, family, method=None):
        payload = {"family": family}
        if method is not None:
            payload["method"] = method
        job = self.call("POST", BASE, 202, payload=payload)
        self.assertEqual((job["family"], job["method"]), (family, method or "mendelian"))
        self.assertIn(job["status"], ("queued", "running"))
        return job

    def job(self, job_id):
        return self.call("GET", f"{BASE}/{job_id}", 200, path=f"{BASE}/{{id}}")

    def cancel(self, job_id):
        return self.call("DELETE", f"{BASE}/{job_id}", 200, path=f"{BASE}/{{id}}")

    def result(self, job_id, status=200):
        return self.call("GET", f"{BASE}/{job_id}/result", status, path=f"{BASE}/{{id}}/result")

    def await_terminal(self, job_id, timeout=120):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = self.job(job_id)
            if job["status"] in TERMINAL:
                return job
            time.sleep(0.05)
        self.fail(f"Job {job_id} did not reach a terminal state in {timeout} seconds")

    def candidates(self, family):
        return self.call("GET", f"{BASE}/methods?family={family}", 200, path=f"{BASE}/methods")["methods"]

    def compose_worker(self, *command):
        subprocess.run(["docker", "compose", *command, "worker"], cwd=ROOT, check=True, timeout=30)

    def test_all_family_results_match_independent_exact_solver_and_persist(self):
        enqueued = {family: self.enqueue(family) for family in FAMILIES}
        completed = {}
        for family, job in enqueued.items():
            with self.subTest(family=family):
                ready = self.await_terminal(job["id"])
                self.assertEqual(ready["status"], "succeeded", ready)
                self.assertGreaterEqual(ready["attempts"], 1)
                result = self.result(job["id"])
                independently_reconstructed = expected_result(family)
                compare_result(self, result, independently_reconstructed)
                self.assertEqual(result["family"], family)
                self.assertEqual(result["method"], "mendelian-v1")
                self.assertEqual(result["cohort"], FAMILIES[family][0] or "baseline")
                provenance = result["provenance"]
                self.assertIs(provenance["synthetic"], True)
                self.assertIs(provenance["target_masked"], True)
                self.assertEqual(provenance["observed_count"], FAMILIES[family][1])
                self.assertEqual({sample["person_id"]: {k: sample[k] for k in ("path", "sha256", "vendor")}
                                  for sample in provenance["observations"]},
                                 independently_reconstructed["sources"])
                for checksum in ("pedigree_sha256", "catalog_sha256"):
                    self.assertEqual(provenance[checksum], independently_reconstructed[checksum])
                self.assertEqual(ready["summary"], result["summary"])
                self.assertEqual(ready["version"], f"mendelian-v1:{result['input_sha256']}")
                self.assertEqual(self.cancel(job["id"]), ready, "Cancelling a published job must preserve it")
                self.assertEqual(self.result(job["id"]), result)
                completed[job["id"]] = ready
        history = {job["id"]: job for job in self.call("GET", BASE, 200)["jobs"]}
        self.assertEqual({job_id: history[job_id] for job_id in completed}, completed)
        original = enqueued["olt"]["id"]
        repeated = self.enqueue("olt", "mendelian")
        self.assertNotEqual(repeated["id"], original)
        self.assertEqual(repeated["version"], completed[original]["version"])
        self.assertEqual(self.await_terminal(repeated["id"])["status"], "succeeded")
        self.assertEqual(self.result(repeated["id"]), self.result(original))

    def test_invalid_payload_method_access_and_unknown_job(self):
        self.call("POST", BASE, 422, payload={"family": "not-a-case"})
        self.call("POST", BASE, 422, payload={"method": "mendelian"})
        self.call("POST", BASE, 422, payload={"family": "olt", "method": "invalid-solver"})
        self.call("POST", BASE, 422, payload={"family": "olt", "genotype": "synthetic-value"})
        self.call("POST", BASE, 400, data=b"{", headers={"Content-Type": JSON_TYPE})
        self.call("POST", BASE, 415, data=b"{}", headers={"Content-Type": "text/plain"})
        self.call("POST", BASE, 413, payload={"family": "x" * 1024})
        self.call("POST", BASE, 403, payload={"family": "olt"}, headers={"Sec-Fetch-Site": "cross-site"})
        self.call("GET", f"{BASE}/methods", 400)
        self.call("GET", f"{BASE}/methods?family=invalid", 422, path=f"{BASE}/methods")
        self.assertEqual(self.candidates("wallachia"), ["mendelian"])
        self.assertEqual(self.candidates("transylvania"), ["mendelian"])
        olt_methods = self.candidates("olt")
        self.assertIn(olt_methods, (["mendelian"], ["mendelian", "alphapeel-linked"]))
        self.call("POST", BASE, 422, payload={"family": "wallachia", "method": "alphapeel-linked"})
        if "alphapeel-linked" not in olt_methods:
            unavailable = self.call("POST", BASE, 422, payload={"family": "olt", "method": "alphapeel-linked"})
            self.assertEqual(unavailable["code"], "method_unavailable")
        unknown = f"{BASE}/9223372036854775807"
        self.call("GET", unknown, 404, path=f"{BASE}/{{id}}")
        self.call("DELETE", unknown, 404, path=f"{BASE}/{{id}}")
        self.call("GET", f"{unknown}/result", 404, path=f"{BASE}/{{id}}/result")

    @unittest.skipUnless(LINKED_JOB, "Set DACIA_TEST_LINKED_RESULT_ID to verify a completed optional linked job")
    def test_linked_result_matches_frozen_posterior_and_held_out_score(self):
        job = self.job(LINKED_JOB)
        self.assertEqual((job["family"], job["method"], job["status"]), ("olt", "alphapeel-linked", "succeeded"))
        result = self.result(LINKED_JOB)
        self.assertEqual((result["cohort"], result["method"]), ("best_case", "alphapeel-linked"))
        self.assertEqual(result["provenance"]["observer_count"], 86)
        self.assertEqual(result["provenance"]["chromosome_fits"], 22)
        source = ROOT / "experiments" / "linked-family-comparison" / "olt" / "multilocus"
        with gzip.open(source / "target_predictions.csv.gz", "rt") as stream:
            reference = {row["rsid"]: [Decimal(row[f"p{i}"]) for i in range(3)]
                         for row in csv.DictReader(stream) if (row["arm"], row["method"]) == ("best_case", "multi")}
        counts = Counter()
        accepted = {}
        cutoff = Decimal("0.90")
        for call in result["calls"]:
            rsid = call["marker_id"]
            actual = [Decimal(str(p)) for p in call["probabilities"]]
            self.assertEqual(actual, reference.pop(rsid), rsid)
            ref, alt = (call[k] for k in ("ref_allele", "alt_allele"))
            best = actual.index(max(actual))
            if actual[best] >= cutoff:
                state, letters = "two_copy", [ref] * (2 - best) + [alt] * best
                accepted[rsid] = best
            elif max(1 - actual[2], 1 - actual[0]) >= cutoff:
                state, letters = "one_copy", [ref if actual[2] <= actual[0] else alt]
            else:
                state, letters = "unresolved", []
            self.assertEqual((call["state"], call["alleles"]), (state, sorted(letters)), rsid)
            counts[state] += 1
        self.assertEqual(reference, {})
        self.assertEqual(job["summary"], result["summary"])
        self.assertEqual(result["summary"], {"total": 2464, **{state: counts[state]
                         for state in ("two_copy", "one_copy", "unresolved", "conflict")}})
        with gzip.open(ROOT / "fixtures" / "synthetic" / "olt" / "direct_evidence.csv.gz", "rt") as stream:
            held_out = {row["rsid"]: int(row["truth_alt_dosage"]) for row in csv.DictReader(stream)
                        if row["comparison"] == "1"}
        comparable = accepted.keys() & held_out.keys()
        self.assertEqual((len(held_out), len(comparable), sum(accepted[rsid] == held_out[rsid] for rsid in comparable)),
                         (2458, 2431, 2430))

    @unittest.skipUnless(os.environ.get("DACIA_TEST_DISPOSABLE_WORKER") == "1",
                         "Requires permission to stop/start the Compose worker on the test instance")
    def test_queued_cancellation_and_work_recovery_after_worker_restart(self):
        self.compose_worker("stop")
        try:
            cancelled = self.enqueue("wallachia")
            recovering = self.enqueue("transylvania")
            self.assertEqual(self.enqueue("transylvania")["id"], recovering["id"])
            for pending in (cancelled, recovering):
                current = self.job(pending["id"])
                self.assertEqual((current["status"], current["attempts"]), ("queued", 0))
                self.result(pending["id"], 409)
            self.assertEqual(self.cancel(cancelled["id"])["status"], "cancelled")
            self.assertEqual(self.cancel(cancelled["id"])["attempts"], 0)
            self.result(cancelled["id"], 409)
        finally:
            self.compose_worker("start")

        ready = self.await_terminal(recovering["id"])
        self.assertEqual((ready["status"], ready["attempts"]), ("succeeded", 1))
        self.assertEqual(self.result(recovering["id"])["summary"], ready["summary"])
        self.assertEqual(self.job(cancelled["id"])["status"], "cancelled")
        self.result(cancelled["id"], 409)

    @unittest.skipUnless(os.environ.get("DACIA_TEST_LINKED_WORKER_KILL") == "1",
                         "Requires an exclusively reserved Compose worker with optional AlphaPeel enabled")
    def test_interrupted_running_linked_attempt_is_recovered_after_lease_expiry(self):
        self.assertIn("alphapeel-linked", self.candidates("olt"))
        history = self.call("GET", BASE, 200)["jobs"]
        self.assertTrue(all(job["status"] in TERMINAL for job in history), "Reserve the queue before killing its worker")
        prior = next((job for job in history if job["status"] == "succeeded"), None)
        prior_result = self.result(prior["id"]) if prior else None
        job = self.enqueue("olt", "alphapeel-linked")
        job_id = job["id"]
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            active = self.job(job_id)
            if active["status"] == "running":
                break
            self.assertEqual(active["status"], "queued", active)
            time.sleep(0.05)
        else:
            self.fail(f"Linked job {job_id} did not start")
        self.assertEqual(active["attempts"], 1)
        self.result(job_id, 409)
        try:
            self.compose_worker("kill", "--signal=KILL")
            interrupted = self.job(job_id)
            self.assertEqual((interrupted["status"], interrupted["attempts"]), ("running", 1))
            self.result(job_id, 409)
            if prior:
                self.assertEqual(self.result(prior["id"]), prior_result)
        finally:
            self.compose_worker("start")

        recovered = self.await_terminal(job_id, timeout=240)
        self.assertEqual((recovered["status"], recovered["attempts"]), ("succeeded", 2), recovered)
        self.assertEqual(self.result(job_id)["summary"], recovered["summary"])
        if prior:
            self.assertEqual(self.result(prior["id"]), prior_result)


if __name__ == "__main__":
    unittest.main()
