import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from engines.adapters import discover


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.executable = self.directory / "fictional-engine"
        self.marker = self.directory / "executed"
        self.record = {
            "id": "fictional",
            "nominal_version": "1.4.0",
            "license_decision": "approved-local-discovery",
            "probe": {
                "args": ["--version"],
                "stream": "stdout",
                "output": "Fictional Engine 1.4.0",
            },
        }
        self.registry_file = self.directory / "registry.json"
        self.config_file = self.directory / "config.json"
        self.config = self.script('print("Fictional Engine 1.4.0")')

    def script(self, body):
        script = (
            "#!/usr/bin/python3\n"
            "from pathlib import Path\n"
            f"Path({str(self.marker)!r}).touch()\n"
            f"{body}\n"
        ).encode("utf-8")
        self.executable.write_bytes(script)
        self.executable.chmod(0o700)
        return {
            "path": str(self.executable),
            "sha256": hashlib.sha256(script).hexdigest(),
            "expected_version": "1.4.0",
            "acknowledge_local_rights": True,
        }

    def report(self, configured=True):
        self.registry_file.write_text(
            json.dumps({"schema_version": 1, "engines": [self.record]}), encoding="utf-8"
        )
        self.config_file.write_text(
            json.dumps({"schema_version": 1, "engines": {"fictional": self.config} if configured else {}}),
            encoding="utf-8",
        )
        registry = discover.load_registry(self.registry_file)
        config = discover.load_config(self.config_file, registry)
        return discover.discover(registry, config)["engines"][0]

    def assert_state(self, result, status, reason):
        self.assertEqual(result, {"id": "fictional", "status": status, "reason": reason})

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(Path(discover.__file__).resolve()), *args],
            capture_output=True,
            text=True,
            timeout=5,
        )

    def test_empty_config_reports_optional_engine_absent(self):
        self.assert_state(self.report(configured=False), "absent", "not_configured")
        self.assertFalse(self.marker.exists())

    def test_public_cli_with_no_config(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        registry = discover.load_registry(discover.REGISTRY)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual({row["id"] for row in report["engines"]}, set(registry))
        for row in report["engines"]:
            self.assertEqual(row["status"], "absent")
            self.assertEqual(row["reason"], "not_configured")

    def test_public_cli_cannot_activate_any_real_candidate(self):
        registry = discover.load_registry(discover.REGISTRY)
        self.config_file.write_text(json.dumps({
            "schema_version": 1,
            "engines": {engine_id: self.config for engine_id in registry},
        }), encoding="utf-8")
        result = self.run_cli("--config", str(self.config_file))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)["engines"], [
            {"id": engine_id, "status": "unverified", "reason": "license_review_required"}
            for engine_id in registry
        ])
        self.assertFalse(self.marker.exists())

    def test_exact_version_from_verified_bytes_with_sanitized_launch(self):
        self.config = self.script(
            'import os, sys\n'
            'assert sys.argv[1:] == ["--version"]\n'
            'assert "DACIA_TEST_PRIVATE_VALUE" not in os.environ\n'
            'assert os.getcwd() == os.environ["HOME"]\n'
            'assert list(Path.cwd().iterdir()) == []\n'
            'assert not sys.stdin.read()\n'
            'print("Fictional Engine 1.4.0")'
        )
        with patch.dict(os.environ, {"DACIA_TEST_PRIVATE_VALUE": "fixture-only"}):
            result = self.report()
        self.assertEqual(result, {
            "id": "fictional",
            "status": "compatible",
            "reason": "version_and_sha256_verified",
            "version": "1.4.0",
            "sha256": self.config["sha256"],
        })
        self.assertTrue(self.marker.exists())

    def test_source_rewrite_after_verification_keeps_original_probe(self):
        original_probe = discover.probe_version

        def replace_source_and_probe(fd, probe):
            self.script('print("Fictional Engine 9.9.9")')
            original_probe(fd, probe)

        with patch.object(discover, "probe_version", replace_source_and_probe):
            self.assertEqual(self.report()["status"], "compatible")

    def test_checksum_mismatch_prevents_probe(self):
        self.config["sha256"] = "0" * 64
        self.assert_state(self.report(), "unverified", "sha256_mismatch")
        self.assertFalse(self.marker.exists())

    def test_unacknowledged_license_prevents_probe(self):
        self.config["acknowledge_local_rights"] = False
        self.assert_state(self.report(), "unverified", "operator_acknowledgment_required")
        self.assertFalse(self.marker.exists())

    def test_registry_license_block_prevents_probe(self):
        self.record.update(license_decision="blocked", probe=None)
        self.assert_state(self.report(), "unverified", "license_review_required")
        self.assertFalse(self.marker.exists())

    def test_wrong_configured_version_prevents_probe(self):
        self.config["expected_version"] = "9.9.9"
        self.assert_state(self.report(), "incompatible", "configured_version_mismatch")
        self.assertFalse(self.marker.exists())

    def test_wrong_probed_version_never_reports_compatible(self):
        self.config = self.script('print("Fictional Engine 1.4.01")')
        self.assert_state(self.report(), "incompatible", "probe_version_mismatch")
        self.assertTrue(self.marker.exists())

    def test_failed_probe_with_matching_version_never_reports_compatible(self):
        self.config = self.script('print("Fictional Engine 1.4.0")\nraise SystemExit(1)')
        self.assert_state(self.report(), "unverified", "probe_failed")

    def test_operator_cannot_inject_args(self):
        self.config["args"] = ["--other"]
        self.assert_state(self.report(), "invalid", "invalid_engine_config")
        self.assertFalse(self.marker.exists())

    def test_duplicate_configuration_key_is_rejected(self):
        self.config_file.write_text('{"schema_version": 1, "engines": {}, "engines": {}}')
        with self.assertRaises(discover.DocumentError):
            discover.load_config(self.config_file, {})

    def test_public_cli_reports_invalid_document_without_path(self):
        result = self.run_cli("--config", str(self.config_file))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), {"schema_version": 1, "error": "invalid_config"})

    def test_configured_executable_missing(self):
        self.executable.unlink()
        self.assert_state(self.report(), "absent", "executable_missing")

    def test_symlink_is_invalid(self):
        target = self.directory / "target"
        self.executable.rename(target)
        self.executable.symlink_to(target)
        self.assert_state(self.report(), "invalid", "executable_unreadable")
        self.assertFalse(self.marker.exists())

    def test_fifo_is_invalid_without_waiting_for_a_writer(self):
        self.executable.unlink()
        os.mkfifo(self.executable)
        self.assert_state(self.report(), "invalid", "executable_unreadable")

    def test_denied_effective_execute_access_prevents_probe(self):
        def deny_execute(path, mode, *, effective_ids):
            self.assertTrue(effective_ids)
            self.assertEqual(mode, os.X_OK)
            self.assertTrue(path.startswith("/proc/self/fd/"))
            self.assertTrue(os.path.samestat(os.stat(path), self.executable.stat()))
            return False

        with patch.object(discover.os, "access", side_effect=deny_execute):
            self.assert_state(self.report(), "invalid", "executable_access_denied")
        self.assertFalse(self.marker.exists())

    def test_noexec_mount_prevents_probe(self):
        def noexec_mount(source_fd):
            self.assertTrue(os.path.samestat(os.fstat(source_fd), self.executable.stat()))
            return SimpleNamespace(f_flag=os.ST_NOEXEC)

        with patch.object(discover.os, "fstatvfs", side_effect=noexec_mount):
            self.assert_state(self.report(), "invalid", "executable_noexec_mount")
        self.assertFalse(self.marker.exists())

    def test_missing_effective_access_check_prevents_probe(self):
        with patch.object(discover.os, "access", side_effect=NotImplementedError):
            self.assert_state(self.report(), "unverified", "executable_access_check_unavailable")
        self.assertFalse(self.marker.exists())

    def test_probe_timeout_includes_descendants_holding_pipes(self):
        late_marker = self.directory / "late-write"
        self.config = self.script(
            'import os, time\n'
            'if os.fork() == 0:\n'
            '    time.sleep(0.6)\n'
            f'    Path({str(late_marker)!r}).touch()\n'
        )
        with patch.object(discover, "PROBE_TIMEOUT_SECONDS", 0.2):
            self.assert_state(self.report(), "unverified", "probe_timeout")
        self.assertTrue(self.marker.exists())
        time.sleep(0.65)
        self.assertFalse(late_marker.exists())

    def test_probe_cannot_exceed_combined_output_limit(self):
        self.config = self.script(
            'import os\n'
            'os.write(1, b"x" * 9000)\n'
            'os.write(2, b"y" * 9000)\n'
        )
        self.assert_state(self.report(), "unverified", "probe_output_limit")


if __name__ == "__main__":
    unittest.main()
