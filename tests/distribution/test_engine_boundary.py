"""Offline checks for PRO-5's external-engine distribution policy."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "engines/registry/engines.json"
NOTICES = ROOT / "engines/registry/NOTICES.md"
ENGINE = re.compile(r"hapi[-_]?recap|hapi2|genetio|alphapeel|tinyhouse|gl_auto|(?<![A-Za-z])gigi(?![A-Za-z])|(?<![A-Za-z])morgan(?![A-Za-z])", re.I)
SHIP_DIRS = {"apps", "crates", "engines", "infra", "scripts", ".github"}
VENDOR_DIRS = {"vendor", "vendored", "third_party", "third-party", "external", "node_modules"}

# All three upstream blobs in the audited RECAP repository. Size avoids opening
# unrelated project files when identifying an exact copy under a different name.
RECAP_BLOBS = {
    314: "04d0be0696ec25262360bc80129cc8eb9ee1b10ba006bb4e4b32c9a30ec01d77",
    16937: "85af80107611faecacc940362f8fc1777329b70ad29dc184bcf4b64de36d4a1d",
    34055: "78f27ffee49b740445eae0f3a9ce29d6d4fab42fcc9ceb866bf0ef2bdacb068b",
}
# Git tree IDs cover all indexed paths without opening scientific data files.
RECAP_GIT_BLOBS = {
    b"7bd4ee2d490af9867b666ebad920c7d07a569a06",
    b"cfdc0c2af0e4fa6947cbe49bfb43df63eb696c69",
    b"74668b9af96754329a3e7d6ee33c59b5339425aa",
}


def bundled_engine(path):
    name = path.name.lower()
    if name in {"hapi2", "hapi-recap.py", "hapi_recap.py", "alphapeel", "gigi", "gl_auto"}:
        return True
    if ENGINE.search(name) and name.endswith((".zip", ".tgz", ".tar.gz", ".bz2", ".xz",
                                              ".whl", ".jar", ".so", ".a", ".o", ".exe", ".dll")):
        return True
    return any(p.lower() in VENDOR_DIRS for p in path.parts) and bool(ENGINE.search(path.as_posix()))


def build_or_dependency_file(path):
    return (path.name in {".gitmodules", "Cargo.toml", "Cargo.lock", "build.rs", "CMakeLists.txt",
                          "Makefile", "package.json", "package-lock.json", "pyproject.toml"}
            or "dockerfile" in path.name.lower()
            or path.name.startswith(("requirements", "compose")) and path.suffix in {".txt", ".yaml", ".yml"})


def forbidden_declaration(path, content):
    # Join backslash continuations so split commands receive the same check.
    text = content.replace("\\\n", " ")
    for line in text.splitlines():
        line = line.strip()
        if not line or (line.startswith(("#", "//")) and not line.startswith(("#[link", "#include"))):
            continue
        if not ENGINE.search(line):
            continue
        if build_or_dependency_file(path):
            return True
        if re.search(r"\b(curl|wget|git\s+clone|pip3?\s+install|cargo\s+add|npm\s+install|"
                     r"apt(?:-get)?\s+install|urlopen|urlretrieve|requests\.get|fetch)\b", line, re.I):
            return True
        if re.search(r"rustc-link|#\[link\(|-l(?:genetio|hapi2)|#include\s|^\s*import\s|^\s*from\s", line, re.I):
            return True
    return False


class DistributionBoundaryTests(unittest.TestCase):
    def test_registry_records_source_and_operator_rights_separately(self):
        doc = json.loads(REGISTRY.read_text())
        self.assertEqual(doc["schema_version"], 1)
        self.assertEqual(doc["distribution_policy"], {
            "model": "bring_your_own_engine", "bundle_upstream_assets": False,
            "download_engines": False, "link_engines_into_core": False,
            "operator_binary_digest_required": True,
        })
        entries = {e["id"]: e for e in doc["engines"]}
        self.assertEqual(len(entries), len(doc["engines"]))
        self.assertEqual(set(entries), {"hapi2", "hapi-recap", "alphapeel", "gigi", "morgan"})
        notices = NOTICES.read_text()
        for engine in entries.values():
            with self.subTest(engine=engine["id"]):
                self.assertIn(engine["name"], notices)
                self.assertEqual(engine["distribution"], "operator_supplied")
                self.assertEqual(engine["license_decision"], "blocked")
                self.assertIsNone(engine["probe"])
                self.assertNotIn("binary_sha256", engine)
                self.assertNotIn("download_url", engine)
                self.assertRegex(engine["source_revision"], r"^(?:[0-9a-f]{40}|[0-9]+(?:\.[0-9]+)+)$")
                self.assertTrue(engine["source_url"].startswith("https://"))
                self.assertTrue(engine["licenses"])
                for finding in engine["licenses"]:
                    self.assertTrue(finding["evidence_url"].startswith("https://"))
                    if finding["document_sha256"] is not None:
                        self.assertRegex(finding["document_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(entries["alphapeel"]["authorization"], "license_audit_pending")
        self.assertIsNone(entries["alphapeel"]["licenses"][1]["license_id"])
        for name in ("hapi2", "hapi-recap", "gigi", "morgan"):
            self.assertEqual(entries[name]["authorization"], "operator_license_required")
        self.assertIn("genetio", entries["hapi2"]["licenses"][1]["component"])
        self.assertIn("GPL", entries["hapi2"]["licenses"][1]["license_id"])
        self.assertEqual(entries["hapi-recap"]["licenses"][0]["license_id"], "LicenseRef-23andMe-HAPI-RECAP")

    def test_project_files_and_packaging(self):
        indexed = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT)
        for record in indexed.split(b"\0"):
            if record:
                header = record.split(b"\t", 1)[0]
                self.assertNotIn(header.split()[1], RECAP_GIT_BLOBS)
        listed = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT)
        violations = []
        for encoded in listed.split(b"\0"):
            if not encoded:
                continue
            path = Path(encoded.decode())
            file = ROOT / path
            if bundled_engine(path):
                violations.append(f"engine artifact: {path}")
                continue
            if file.is_symlink():
                if bundled_engine(file.readlink()):
                    violations.append(f"link to engine artifact: {path}")
                continue
            if not file.is_file():
                continue
            # Restrict content reads to packaging, core, engine and documentation
            # trees. Fixtures and scientific validation stores are never inputs.
            if path.parts[0] in SHIP_DIRS | {"docs"} or len(path.parts) == 1:
                digest = RECAP_BLOBS.get(file.stat().st_size)
                if digest and hashlib.sha256(file.read_bytes()).hexdigest() == digest:
                    violations.append(f"verbatim upstream asset: {path}")
            if (len(path.parts) == 1 or path.parts[0] in SHIP_DIRS) and (
                build_or_dependency_file(path) or path.suffix in {
                    ".sh", ".rs", ".cc", ".c", ".py", ".yml", ".yaml", ".js", ".ts", ".tsx", ".jsx"}
            ):
                if forbidden_declaration(path, file.read_text(encoding="utf-8", errors="replace")):
                    violations.append(f"engine dependency, link or acquisition: {path}")
        self.assertEqual(violations, [])

    def test_detector_rejects_forbidden_inputs_and_accepts_citations(self):
        for name in ("engines/vendor/genetio/nuclearfamily.cc", "infra/hapi-recap.py",
                     "apps/worker/bin/gl_auto", "engines/GIGI_v1.06.1.zip"):
            self.assertTrue(bundled_engine(Path(name)))
        for name, contents in (("Dockerfile", "RUN pip install AlphaPeel"),
                               ("build.rs", 'println!("cargo:rustc-link-lib=static=genetio")'),
                               ("script.sh", "git clone https://github.com/williamslab/hapi-recap"),
                               ("page.ts", 'fetch("https://example.invalid/hapi2")'),
                               ("main.rs", '#[link(name="genetio")]')):
            self.assertTrue(forbidden_declaration(Path(name), contents))
        self.assertFalse(forbidden_declaration(Path("source.py"), '# Read HAPI2 notices.'))
        self.assertFalse(bundled_engine(Path("docs/science/engine-inventory.md")))
