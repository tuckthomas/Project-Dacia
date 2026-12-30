#!/usr/bin/env python3
"""Start the local Project Dacia development stack via Docker Compose or native fallback."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from check_demo import check as check_demo


ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / "data" / "dev-stack.json"


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        probe = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        return probe.returncode == 0 and bool(probe.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def ensure_dotenv() -> None:
    env_file = ROOT / ".env"
    if env_file.exists():
        return
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    with os.fdopen(os.open(env_file, flags, 0o600), "w", encoding="utf-8") as config:
        config.write(
            f"POSTGRES_USER=dacia\nPOSTGRES_DB=dacia\nPOSTGRES_PASSWORD={secrets.token_hex(32)}\n"
        )


def start_compose() -> int:
    ensure_dotenv()
    compose = ["docker", "compose", "-f", "compose.yaml"]
    if os.environ.get("DACIA_BUILD_CA_FILE"):
        compose.extend(["-f", "infra/compose.build-ca.yaml"])
    if os.environ.get("DACIA_WORKER_COMPOSE_FILE"):
        compose.extend(["-f", os.environ["DACIA_WORKER_COMPOSE_FILE"]])
    subprocess.run([*compose, "config", "--quiet"], cwd=ROOT, check=True)
    subprocess.run([*compose, "up", "--build", "--detach", "--wait"], cwd=ROOT, check=True)
    check_demo("http://127.0.0.1:5173")
    return 0


def ensure_pgserver():
    try:
        import pgserver  # type: ignore[import-not-found]
    except ImportError:
        print("Installing local embedded PostgreSQL helper (pgserver)...", flush=True)
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "pgserver"],
            cwd=ROOT,
            check=True,
        )
        import pgserver  # type: ignore[import-not-found]

    pg_share = Path(pgserver.__file__).resolve().parent / "pginstall" / "share" / "postgresql"
    pg_tz = pg_share / "timezone"
    if pg_share.is_dir() and not (pg_tz / "UTC").is_file():
        try:
            import tzdata  # type: ignore[import-not-found]
        except ImportError:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "tzdata"],
                cwd=ROOT,
                check=True,
            )
            import tzdata  # type: ignore[import-not-found]

        zoneinfo = Path(tzdata.__file__).resolve().parent / "zoneinfo"
        for src in zoneinfo.rglob("*"):
            rel = src.relative_to(zoneinfo)
            if any(part.startswith("__") or part.endswith(".py") for part in rel.parts):
                continue
            if src.name in {"zones", "tzdata.zi", "leapseconds"}:
                continue
            dst = pg_tz / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

    return pgserver


def find_free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


class EmbeddedPostgres:
    """Manage a user-space PostgreSQL instance backed by pgserver's bundled binaries."""

    def __init__(self, pgdata: Path) -> None:
        pgserver = ensure_pgserver()
        suffix = ".exe" if os.name == "nt" else ""
        self.bin_dir = Path(pgserver.__file__).resolve().parent / "pginstall" / "bin"
        self.initdb_bin = self.bin_dir / f"initdb{suffix}"
        self.pg_ctl_bin = self.bin_dir / f"pg_ctl{suffix}"
        self.pgdata = pgdata.resolve()
        self.log_file = self.pgdata.parent / f"{self.pgdata.name}.log"
        self.started_by_us = False
        self.port: int | None = None

    def _run_tool(self, cmd: list[str], timeout: float = 30.0) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as out_f, tempfile.TemporaryFile(
            "w+", encoding="utf-8", errors="replace"
        ) as err_f:
            proc = subprocess.run(
                cmd,
                cwd=ROOT,
                stdout=out_f,
                stderr=err_f,
                timeout=timeout,
                check=False,
            )
            out_f.seek(0)
            err_f.seek(0)
            return subprocess.CompletedProcess(cmd, proc.returncode, out_f.read(), err_f.read())

    def _running_port(self) -> int | None:
        status = self._run_tool([str(self.pg_ctl_bin), "-D", str(self.pgdata), "status"], timeout=5.0)
        if status.returncode != 0:
            return None
        pid_file = self.pgdata / "postmaster.pid"
        if not pid_file.is_file():
            return None
        lines = pid_file.read_text(encoding="utf-8", errors="replace").splitlines()
        return int(lines[3].strip()) if len(lines) >= 4 and lines[3].strip().isdigit() else None

    def start(self) -> str:
        self.pgdata.parent.mkdir(parents=True, exist_ok=True)
        if not (self.pgdata / "PG_VERSION").is_file():
            self.pgdata.mkdir(parents=True, exist_ok=True)
            init_res = self._run_tool(
                [
                    str(self.initdb_bin),
                    "-D",
                    str(self.pgdata),
                    "--auth=trust",
                    "--auth-local=trust",
                    "--encoding=utf8",
                    "-U",
                    "postgres",
                ],
                timeout=60.0,
            )
            if init_res.returncode != 0:
                raise RuntimeError(f"initdb failed:\n{init_res.stdout}\n{init_res.stderr}")

        existing_port = self._running_port()
        if existing_port is not None:
            self.port = existing_port
            return self.uri

        # Remove any legacy log file placed inside PGDATA so Windows crash recovery fsync succeeds.
        legacy_log = self.pgdata / "log"
        if legacy_log.is_file():
            try:
                legacy_log.unlink()
            except OSError:
                pass

        port = find_free_port("127.0.0.1")
        start_res = self._run_tool(
            [
                str(self.pg_ctl_bin),
                "-D",
                str(self.pgdata),
                "-w",
                "-l",
                str(self.log_file),
                "-o",
                f'-F -h 127.0.0.1 -p {port} -k ""' if os.name != "nt" else f'-F -h "127.0.0.1" -p {port}',
                "start",
            ],
            timeout=30.0,
        )
        if start_res.returncode != 0:
            log_tail = (
                self.log_file.read_text(encoding="utf-8", errors="replace")[-2000:]
                if self.log_file.is_file()
                else ""
            )
            raise RuntimeError(
                f"pg_ctl start failed:\n{start_res.stdout}\n{start_res.stderr}\n{log_tail}"
            )
        self.port = port
        self.started_by_us = True
        return self.uri

    @property
    def uri(self) -> str:
        assert self.port is not None
        return f"postgresql://postgres@127.0.0.1:{self.port}/postgres"

    def cleanup(self) -> None:
        if not self.started_by_us:
            return
        self.stop()
        self.started_by_us = False

    def stop(self) -> None:
        if (self.pgdata / "postmaster.pid").is_file():
            self._run_tool(
                [str(self.pg_ctl_bin), "-D", str(self.pgdata), "-m", "fast", "-w", "stop"],
                timeout=15.0,
            )


def port_listening(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def wait_http_ok(url: str, timeout_seconds: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=2) as response:
                if 200 <= response.status < 300:
                    return
        except Exception as exc:  # noqa: BLE001
            last_error = exc
        time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for {url} ({last_error})")


def binary_path(name: str) -> Path:
    suffix = ".exe" if os.name == "nt" else ""
    return ROOT / "target" / "debug" / f"{name}{suffix}"


def npm_executable() -> str:
    candidates = ("npm.cmd", "npm") if os.name == "nt" else ("npm",)
    for candidate in candidates:
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise RuntimeError("npm is required to start the web development server")


def terminate_process(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def run_native(args: argparse.Namespace) -> int:
    if not args.no_build or not (
        binary_path("dacia-api").is_file() and binary_path("dacia-worker").is_file()
    ):
        print("Building dacia-api and dacia-worker...", flush=True)
        subprocess.run(
            ["cargo", "build", "--locked", "-p", "dacia-api", "-p", "dacia-worker"],
            cwd=ROOT,
            check=True,
        )

    if not args.backend_only and not (ROOT / "apps" / "web" / "node_modules").is_dir():
        print("Installing apps/web dependencies...", flush=True)
        subprocess.run([npm_executable(), "--prefix", "apps/web", "ci"], cwd=ROOT, check=True)

    pg_instance: EmbeddedPostgres | None = None
    database_url = args.database_url or os.environ.get("DATABASE_URL")
    if not database_url:
        pgdata = Path(args.pgdata).resolve()
        print(f"Starting embedded PostgreSQL in {pgdata}...", flush=True)
        pg_instance = EmbeddedPostgres(pgdata)
        database_url = pg_instance.start()

    children: list[subprocess.Popen[bytes]] = []
    stopping = False

    def handle_signal(_signum: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, handle_signal)

    try:
        api_env = {
            **os.environ,
            "DATABASE_URL": database_url,
            "DACIA_BIND": args.api_bind,
        }
        worker_env = {
            **os.environ,
            "DATABASE_URL": database_url,
        }

        print(f"Starting dacia-api on http://{args.api_bind} ...", flush=True)
        api_proc = subprocess.Popen([str(binary_path("dacia-api"))], cwd=ROOT, env=api_env)
        children.append(api_proc)

        wait_http_ok(f"http://{args.api_bind}/readyz", timeout_seconds=35.0)

        print("Starting dacia-worker...", flush=True)
        worker_proc = subprocess.Popen(
            [str(binary_path("dacia-worker"))], cwd=ROOT, env=worker_env
        )
        children.append(worker_proc)

        web_base = f"http://{args.web_host}:{args.web_port}"
        if not args.backend_only:
            if port_listening(args.web_host, args.web_port):
                print(f"Reusing existing web server on {web_base}", flush=True)
            else:
                print(f"Starting Vite dev server on {web_base} ...", flush=True)
                web_env = {
                    **os.environ,
                    "DACIA_API_TARGET": f"http://{args.api_bind}",
                }
                web_proc = subprocess.Popen(
                    [
                        npm_executable(),
                        "--prefix",
                        "apps/web",
                        "run",
                        "dev",
                        "--",
                        "--host",
                        args.web_host,
                        "--port",
                        str(args.web_port),
                    ],
                    cwd=ROOT,
                    env=web_env,
                )
                children.append(web_proc)
                wait_http_ok(f"{web_base}/", timeout_seconds=30.0)

            check_demo(web_base)
        else:
            print(
                f"Backend ready at http://{args.api_bind} (worker active).",
                flush=True,
            )

        if args.once:
            return 0

        print("Local development stack is running. Press Ctrl+C to stop.", flush=True)
        while not stopping:
            for proc in children:
                code = proc.poll()
                if code is not None:
                    raise RuntimeError(f"Process {proc.args!r} exited unexpectedly with code {code}")
            time.sleep(0.5)
        return 0
    finally:
        for proc in reversed(children):
            terminate_process(proc)
        if pg_instance is not None:
            try:
                pg_instance.cleanup()
            except Exception:  # noqa: BLE001
                pass


def stop_native(pgdata_arg: str) -> int:
    if STATE_FILE.is_file():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            state = {}
        pid = state.get("pid")
        if isinstance(pid, int):
            try:
                import psutil  # type: ignore[import-not-found]

                if psutil.pid_exists(pid):
                    parent = psutil.Process(pid)
                    descendants = parent.children(recursive=True)
                    for child in reversed(descendants):
                        child.terminate()
                    parent.terminate()
                    psutil.wait_procs([*descendants, parent], timeout=5)
            except Exception:  # noqa: BLE001
                pass
        pgdata_str = state.get("pgdata", pgdata_arg)
        try:
            STATE_FILE.unlink()
        except OSError:
            pass
    else:
        pgdata_str = pgdata_arg

    pgdata = Path(pgdata_str).resolve()
    if (pgdata / "PG_VERSION").is_file():
        EmbeddedPostgres(pgdata).stop()
    print("Stopped native local development stack.", flush=True)
    return 0


def start_detached(args: argparse.Namespace) -> int:
    if not args.no_build or not (
        binary_path("dacia-api").is_file() and binary_path("dacia-worker").is_file()
    ):
        print("Building dacia-api and dacia-worker...", flush=True)
        subprocess.run(
            ["cargo", "build", "--locked", "-p", "dacia-api", "-p", "dacia-worker"],
            cwd=ROOT,
            check=True,
        )
    if not args.backend_only and not (ROOT / "apps" / "web" / "node_modules").is_dir():
        print("Installing apps/web dependencies...", flush=True)
        subprocess.run([npm_executable(), "--prefix", "apps/web", "ci"], cwd=ROOT, check=True)

    # Ensure pgserver and timezone data exist before detaching.
    if not (args.database_url or os.environ.get("DATABASE_URL")):
        ensure_pgserver()

    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    supervisor_log = STATE_FILE.parent / "dev-supervisor.log"
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--native",
        "--no-build",
        "--api-bind",
        args.api_bind,
        "--web-host",
        args.web_host,
        "--web-port",
        str(args.web_port),
        "--pgdata",
        str(Path(args.pgdata).resolve()),
    ]
    if args.backend_only:
        cmd.append("--backend-only")
    if args.database_url:
        cmd.extend(["--database-url", args.database_url])

    popen_kwargs: dict[str, object] = {
        "cwd": ROOT,
        "stdin": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = (
            subprocess.CREATE_NEW_PROCESS_GROUP
            | subprocess.DETACHED_PROCESS
            | subprocess.CREATE_NO_WINDOW
        )
    else:
        popen_kwargs["start_new_session"] = True

    with supervisor_log.open("a", encoding="utf-8") as log_handle:
        proc = subprocess.Popen(cmd, stdout=log_handle, stderr=log_handle, **popen_kwargs)  # type: ignore[arg-type]

    STATE_FILE.write_text(
        json.dumps(
            {
                "pid": proc.pid,
                "api_bind": args.api_bind,
                "web_host": args.web_host,
                "web_port": args.web_port,
                "pgdata": str(Path(args.pgdata).resolve()),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    wait_http_ok(f"http://{args.api_bind}/readyz", timeout_seconds=40.0)
    if not args.backend_only:
        web_base = f"http://{args.web_host}:{args.web_port}"
        wait_http_ok(f"{web_base}/", timeout_seconds=30.0)
        check_demo(web_base)
        print(
            f"Native development stack detached (PID {proc.pid}) at {web_base} "
            "(stop with: python scripts/dev.py --stop)",
            flush=True,
        )
    else:
        print(
            f"Native backend detached (PID {proc.pid}) at http://{args.api_bind} "
            "(stop with: python scripts/dev.py --stop)",
            flush=True,
        )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--native",
        action="store_true",
        help="Skip Docker Compose and run embedded PostgreSQL + native Rust/Vite services.",
    )
    parser.add_argument(
        "--detach",
        action="store_true",
        help="Run the native development stack in the background and exit once ready.",
    )
    parser.add_argument(
        "--stop",
        action="store_true",
        help="Stop a detached native development stack (or Docker Compose stack if active).",
    )
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="Start PostgreSQL, dacia-api, and dacia-worker without starting Vite.",
    )
    parser.add_argument(
        "--no-build",
        action="store_true",
        help="Skip cargo build when debug binaries already exist.",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Verify startup and readiness, then exit cleanly.",
    )
    parser.add_argument(
        "--api-bind",
        default=os.environ.get("DACIA_BIND", "127.0.0.1:8080"),
        help="Socket address for dacia-api (default: 127.0.0.1:8080).",
    )
    parser.add_argument(
        "--web-host",
        default="127.0.0.1",
        help="Host interface for the Vite dev server (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--web-port",
        type=int,
        default=5173,
        help="Port for the Vite dev server (default: 5173).",
    )
    parser.add_argument(
        "--pgdata",
        default=str(ROOT / "data" / "dev-pgdata"),
        help="Directory for embedded PostgreSQL data (default: data/dev-pgdata).",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Optional existing PostgreSQL DATABASE_URL instead of embedded pgserver.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.stop:
        if not args.native and docker_available():
            subprocess.run(["docker", "compose", "down"], cwd=ROOT, check=False)
        return stop_native(args.pgdata)
    if not args.native and not args.backend_only and docker_available():
        return start_compose()
    if not args.native and not args.backend_only:
        print(
            "Docker daemon unavailable; falling back to native PostgreSQL + Rust + Vite stack.",
            flush=True,
        )
    if args.detach:
        return start_detached(args)
    return run_native(args)


if __name__ == "__main__":
    raise SystemExit(main())
