"""WP-00 local capability discovery for optional, separately supplied engines."""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time


REGISTRY = Path(__file__).resolve().parents[1] / "registry" / "engines.json"
SCHEMA_VERSION = 1
MAX_JSON_BYTES = 64 * 1024
MAX_EXECUTABLE_BYTES = 256 * 1024 * 1024
MAX_OUTPUT_BYTES = 16 * 1024
PROBE_TIMEOUT_SECONDS = 2.0
ID_PATTERN = re.compile(r"[a-z][a-z0-9-]{0,39}")
SHA256_PATTERN = re.compile(r"[a-fA-F0-9]{64}")
CONFIG_FIELDS = {"path", "sha256", "expected_version", "acknowledge_local_rights"}
# Linux UAPI values from <linux/fcntl.h> for Python builds without seal constants.
F_ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
IMMUTABLE_FILE_SEALS = (
    getattr(fcntl, "F_SEAL_SEAL", 0x01)
    | getattr(fcntl, "F_SEAL_SHRINK", 0x02)
    | getattr(fcntl, "F_SEAL_GROW", 0x04)
    | getattr(fcntl, "F_SEAL_WRITE", 0x08)
)


class DocumentError(ValueError):
    """A JSON file failed the discovery contract."""


class DiscoveryFailure(Exception):
    def __init__(self, status, reason):
        self.status = status
        self.reason = reason


@contextmanager
def open_regular_file(path):
    # Inspect the referenced inode before opening it for data access.
    reference = os.open(path, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(reference)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("expected a regular file")
        with open(f"/proc/self/fd/{reference}", "rb") as source:
            yield source, info
    finally:
        os.close(reference)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DocumentError("duplicate key")
        result[key] = value
    return result


def invalid_json_constant(_):
    raise DocumentError("invalid JSON constant")


def load_document(path):
    with open_regular_file(path) as (source, _):
        data = source.read(MAX_JSON_BYTES + 1)
    if len(data) > MAX_JSON_BYTES:
        raise DocumentError("oversized document")
    document = json.loads(
        data.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_json_constant
    )
    if (
        not isinstance(document, dict)
        or type(document.get("schema_version")) is not int
        or document["schema_version"] != SCHEMA_VERSION
    ):
        raise DocumentError("invalid schema version")
    return document


def version_string(value):
    return isinstance(value, str) and 0 < len(value) <= 100 and value.isprintable()


def load_registry(path):
    records = load_document(path).get("engines")
    if not isinstance(records, list) or not records:
        raise DocumentError("expected registry engines")

    registry = {}
    for record in records:
        if not isinstance(record, dict):
            raise DocumentError("invalid engine record")
        engine_id = record.get("id")
        version = record.get("nominal_version")
        decision = record.get("license_decision")
        probe = record.get("probe")
        if (
            not isinstance(engine_id, str)
            or not ID_PATTERN.fullmatch(engine_id)
            or engine_id in registry
            or (version is not None and not version_string(version))
            or decision not in ("blocked", "approved-local-discovery")
            or "nominal_version" not in record
            or "probe" not in record
        ):
            raise DocumentError("invalid engine registry entry")
        if decision == "blocked":
            if probe is not None:
                raise DocumentError("blocked engine has an active probe")
        elif (
            not version_string(version)
            or not isinstance(probe, dict)
            or probe.keys() != {"args", "stream", "output"}
            or probe["args"] != ["--version"]
            or probe["stream"] not in ("stdout", "stderr")
            or not version_string(probe["output"])
        ):
            raise DocumentError("invalid version probe")
        registry[engine_id] = record
    return registry


def load_config(path, registry):
    if path is None:
        return {}
    document = load_document(path)
    engines = document.get("engines")
    if (
        document.keys() != {"schema_version", "engines"}
        or not isinstance(engines, dict)
        or engines.keys() - registry.keys()
    ):
        raise DocumentError("invalid engine configuration")
    return engines


def valid_config(config):
    path = config.get("path") if isinstance(config, dict) else None
    return (
        isinstance(config, dict)
        and config.keys() == CONFIG_FIELDS
        and isinstance(path, str)
        and path.startswith("/")
        and "\0" not in path
        and isinstance(config["sha256"], str)
        and SHA256_PATTERN.fullmatch(config["sha256"]) is not None
        and version_string(config["expected_version"])
        and type(config["acknowledge_local_rights"]) is bool
    )


def check_executable_access(source_fd):
    try:
        if os.fstatvfs(source_fd).f_flag & os.ST_NOEXEC:
            raise DiscoveryFailure("invalid", "executable_noexec_mount")
        can_execute = os.access(f"/proc/self/fd/{source_fd}", os.X_OK, effective_ids=True)
    except (AttributeError, NotImplementedError, OSError):
        raise DiscoveryFailure("unverified", "executable_access_check_unavailable") from None
    if not can_execute:
        raise DiscoveryFailure("invalid", "executable_access_denied")


def copy_executable(path, fd):
    """Hash the same bytes copied for launch, even if the source is replaced."""
    digest = hashlib.sha256()
    copied = 0
    try:
        with open_regular_file(path) as (source, info):
            if info.st_mode & 0o111 == 0 or info.st_mode & (stat.S_ISUID | stat.S_ISGID):
                raise DiscoveryFailure("invalid", "invalid_executable_mode")
            check_executable_access(source.fileno())
            if not 0 < info.st_size <= MAX_EXECUTABLE_BYTES:
                raise DiscoveryFailure("invalid", "invalid_executable_size")
            with os.fdopen(os.dup(fd), "wb") as snapshot:
                while chunk := source.read(1024 * 1024):
                    copied += len(chunk)
                    if copied > MAX_EXECUTABLE_BYTES:
                        raise DiscoveryFailure("invalid", "invalid_executable_size")
                    snapshot.write(chunk)
                    digest.update(chunk)
    except FileNotFoundError:
        raise DiscoveryFailure("absent", "executable_missing") from None
    except (OSError, ValueError):
        raise DiscoveryFailure("invalid", "executable_unreadable") from None

    return digest.hexdigest()


@contextmanager
def verified_executable(path, expected_sha256):
    try:
        fd = os.memfd_create("dacia-engine-discovery", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    except (AttributeError, OSError):
        raise DiscoveryFailure("unverified", "executable_snapshot_unavailable") from None
    try:
        if copy_executable(path, fd) != expected_sha256:
            raise DiscoveryFailure("unverified", "sha256_mismatch")
        try:
            os.fchmod(fd, 0o500)
            fcntl.fcntl(fd, F_ADD_SEALS, IMMUTABLE_FILE_SEALS)
        except OSError:
            raise DiscoveryFailure("unverified", "executable_snapshot_unavailable") from None
        yield fd
    finally:
        os.close(fd)


def collect_probe_output(process, deadline):
    output = {"stdout": bytearray(), "stderr": bytearray()}
    total = 0
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ, "stdout")
        selector.register(process.stderr, selectors.EVENT_READ, "stderr")

        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise DiscoveryFailure("unverified", "probe_timeout")
            for key, _ in selector.select(remaining):
                chunk = os.read(key.fd, min(4096, MAX_OUTPUT_BYTES - total + 1))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                total += len(chunk)
                if total > MAX_OUTPUT_BYTES:
                    raise DiscoveryFailure("unverified", "probe_output_limit")
                output[key.data].extend(chunk)
    # Observe exit without reaping so cleanup still owns the child's process group ID.
    while True:
        info = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        if info is not None:
            if info.si_code != os.CLD_EXITED or info.si_status != 0:
                raise DiscoveryFailure("unverified", "probe_failed")
            return output
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise DiscoveryFailure("unverified", "probe_timeout")
        time.sleep(min(0.01, remaining))


def probe_version(fd, probe):
    try:
        with tempfile.TemporaryDirectory(prefix="dacia-engine-discovery-", dir="/tmp") as scratch:
            env = {
                "HOME": scratch,
                "TMPDIR": scratch,
                "XDG_CACHE_HOME": scratch,
                "XDG_CONFIG_HOME": scratch,
                "LC_ALL": "C",
                "PATH": "/usr/bin:/bin",
            }
            executable = f"/proc/self/fd/{fd}"
            deadline = time.monotonic() + PROBE_TIMEOUT_SECONDS
            with subprocess.Popen(
                [executable, *probe["args"]],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=scratch,
                env=env,
                shell=False,
                close_fds=True,
                pass_fds=(fd,),
                start_new_session=True,
            ) as process:
                try:
                    output = collect_probe_output(process, deadline)
                finally:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
    except OSError:
        raise DiscoveryFailure("unverified", "probe_failed") from None

    response = output[probe["stream"]].removesuffix(b"\n")
    if response != probe["output"].encode("utf-8"):
        raise DiscoveryFailure("incompatible", "probe_version_mismatch")


def inspect_engine(record, config):
    if not valid_config(config):
        raise DiscoveryFailure("invalid", "invalid_engine_config")
    if not config["acknowledge_local_rights"]:
        raise DiscoveryFailure("unverified", "operator_acknowledgment_required")
    if record["license_decision"] != "approved-local-discovery":
        raise DiscoveryFailure("unverified", "license_review_required")
    if config["expected_version"] != record["nominal_version"]:
        raise DiscoveryFailure("incompatible", "configured_version_mismatch")
    sha256 = config["sha256"].lower()
    with verified_executable(config["path"], sha256) as fd:
        probe_version(fd, record["probe"])
    return {
        "status": "compatible",
        "reason": "version_and_sha256_verified",
        "version": record["nominal_version"],
        "sha256": sha256,
    }


def discover(registry, config):
    results = []
    for engine_id, record in registry.items():
        result = {"id": engine_id}
        if engine_id not in config:
            result.update(status="absent", reason="not_configured")
        else:
            try:
                result.update(inspect_engine(record, config[engine_id]))
            except DiscoveryFailure as failure:
                result.update(status=failure.status, reason=failure.reason)
        results.append(result)
    return {"schema_version": SCHEMA_VERSION, "engines": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="operator's local discovery JSON file")
    args = parser.parse_args(argv)

    try:
        registry = load_registry(REGISTRY)
    except (OSError, RecursionError, ValueError):
        print(json.dumps({"schema_version": SCHEMA_VERSION, "error": "invalid_registry"}))
        return 2
    try:
        config = load_config(args.config, registry)
    except (OSError, RecursionError, ValueError):
        print(json.dumps({"schema_version": SCHEMA_VERSION, "error": "invalid_config"}))
        return 2

    print(json.dumps(discover(registry, config), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
