"""Keep the shared Compose build context limited to reviewed inputs."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / ".dockerignore"
BUILD_INPUTS = {
    "infra/Dockerfile.rust",
    "infra/Dockerfile.web",
    "Cargo.toml",
    "Cargo.lock",
    "apps/api/Cargo.toml",
    "apps/api/build.rs",
    "apps/api/migrations/202612020001_create_demo_pedigree.sql",
    "apps/api/src/demo.rs",
    "apps/api/src/main.rs",
    "apps/worker/Cargo.toml",
    "apps/worker/src/main.rs",
    "apps/api/migrations/202612030001_reconstruction_jobs.sql",
    "apps/api/src/jobs.rs",
    "apps/worker/src/linked.rs",
    "crates/jobs/Cargo.toml",
    "crates/jobs/src/lib.rs",
    "crates/jobs/src/tests.rs",
    "crates/postgres/Cargo.toml",
    "crates/postgres/src/lib.rs",
    "crates/reconstruction/Cargo.toml",
    "crates/reconstruction/src/lib.rs",
    "crates/reconstruction/src/pedigree.rs",
    "crates/reconstruction/src/tests.rs",
    "crates/reconstruction/data/markers.tsv",
    "crates/reconstruction/data/wallachia.json",
    "crates/reconstruction/data/transylvania.json",
    "crates/reconstruction/data/olt.json",
    "apps/web/src/ReconstructionPanel.tsx",
    "apps/web/tools/readability.ts",
    "apps/web/src/reconstruction.ts",
    "apps/web/src/reconstruction.css",
    "fixtures/synthetic/pedigree.json",
    "apps/web/index.html",
    "apps/web/package.json",
    "apps/web/package-lock.json",
    "apps/web/tsconfig.json",
    "apps/web/vite.config.ts",
    "apps/web/src/Tree.tsx",
    "apps/web/src/Workspace.tsx",
    "apps/web/src/main.tsx",
    "apps/web/src/pedigree.ts",
    "apps/web/src/styles.css",
    "apps/web/src/Reports.tsx",
    "apps/web/src/ReportEvidence.tsx",
    "apps/web/src/report.ts",
    "apps/web/src/reports.css",
    "apps/web/public/reports/wallachia.json",
    "apps/web/public/reports/wallachia.pdf",
    "apps/web/public/reports/transylvania.json",
    "apps/web/public/reports/transylvania.pdf",
    "apps/web/public/reports/wallachia-guide.pdf",
    "apps/web/public/reports/wallachia-technical.pdf",
    "apps/web/public/reports/transylvania-guide.pdf",
    "apps/web/public/reports/transylvania-technical.pdf",
    "apps/web/public/reports/olt.json",
    "apps/web/public/reports/olt-guide.pdf",
    "apps/web/public/reports/olt-technical.pdf",
}


class BuildContextTests(unittest.TestCase):
    def test_policy_allows_only_reviewed_regular_files(self):
        rules = [
            line for line in POLICY.read_text().splitlines()
            if line.strip() and not line.startswith("#")
        ]
        self.assertEqual(rules[0], "**")
        self.assertCountEqual(rules[1:], ["!" + name for name in BUILD_INPUTS])
        for name in BUILD_INPUTS:
            path = ROOT / name
            with self.subTest(name=name):
                self.assertTrue(path.is_file())
                self.assertEqual(path.resolve(), path)
        for name in ("infra/Dockerfile.rust", "infra/Dockerfile.web"):
            override = ROOT / (name + ".dockerignore")
            self.assertFalse(override.exists() or override.is_symlink(), name)

    def test_buildkit_copies_only_the_allowlist(self):
        if shutil.which("docker") is None:
            self.skipTest("BuildKit check requires a local Docker daemon")
        status = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if status.returncode or not status.stdout.strip():
            self.skipTest("local Docker daemon unavailable")

        # Use a disposable context with inert text in every file, including the
        # fake environment and local-engine files. Never read a developer's copies.
        sentinels = {
            ".env",
            "engines/local/optional-tool",
            "apps/api/bin/optional-tool",
            "apps/worker/src/unreviewed.rs",
            "apps/web/.env.local",
            "apps/web/src/unreviewed.ts",
            "fixtures/synthetic/unreviewed.json",
        }
        with tempfile.TemporaryDirectory() as directory:
            context = Path(directory) / "context"
            output = Path(directory) / "export"
            for name in BUILD_INPUTS | sentinels:
                path = context / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("synthetic context fixture\n")
            shutil.copyfile(POLICY, context / ".dockerignore")
            result = subprocess.run(
                [
                    "docker", "buildx", "build", "--network", "none", "--file", "-",
                    "--output", f"type=local,dest={output}", str(context),
                ],
                input="FROM scratch\nCOPY . /\n",
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()}
            self.assertEqual(actual, BUILD_INPUTS)


if __name__ == "__main__":
    unittest.main()
