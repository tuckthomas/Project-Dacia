"""Measure 10 simultaneous fixture reads against one server with and without real queued work."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import http.client
import json
import math
import os
from pathlib import Path
import platform
from threading import Barrier, Event
from time import monotonic, sleep
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
PEDIGREE = "/api/v1/demo/pedigree"
JOBS = "/api/v1/reconstructions"
READERS = 10
TERMINAL = {"succeeded", "failed", "cancelled"}


def connection(origin):
    client = http.client.HTTPSConnection if origin.scheme == "https" else http.client.HTTPConnection
    return client(origin.hostname, origin.port, timeout=10)


def fetch(client, path, method="GET", payload=None, expected=200):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    client.request(method, path, body, headers)
    response = client.getresponse()
    status, received = response.status, response.read()
    if status != expected:
        raise RuntimeError(f"{method} {path} returned {status} with body {received[:180]!r}")
    return received


def read_load(origin, body, task):
    """Keep one persistent HTTP connection per reader throughout each phase."""
    gate = Barrier(READERS + 1)
    stop = Event()

    def reader():
        client = connection(origin)
        samples = []
        gate.wait(timeout=15)
        try:
            while not stop.is_set():
                started = monotonic()
                received = fetch(client, PEDIGREE)
                finished = monotonic()
                if received != body:
                    raise RuntimeError("Pedigree response bytes changed during reading")
                samples.append((started, finished))
        finally:
            client.close()
        return samples

    with ThreadPoolExecutor(max_workers=READERS) as executor:
        readers = [executor.submit(reader) for _ in range(READERS)]
        gate.wait(timeout=15)
        try:
            observed = task()
        finally:
            stop.set()
        return observed, [sample for future in readers for sample in future.result()]


def active_intervals(client, family, method, count, poll_seconds, timeout, sample_rss):
    runs = []
    next_sample = monotonic()
    for _ in range(count):
        queued_at = monotonic()
        queued = json.loads(fetch(client, JOBS, "POST", {"family": family, "method": method}, expected=202))
        job_id = queued["id"]
        path = f"{JOBS}/{job_id}"
        runs.append({"id": job_id, "intervals": []})
        record = runs[-1]
        first, last = None, None
        deadline = queued_at + timeout
        while monotonic() < deadline:
            sent = monotonic()
            job = json.loads(fetch(client, path))
            returned = monotonic()
            if returned >= next_sample:
                sample_rss()
                next_sample = returned + 0.1
            if job["status"] == "running":
                if first is None:
                    first = returned
                last = sent
            elif first is not None:
                if first < last:
                    record["intervals"].append((first, last))
                first, last = None, None
            if job["status"] in TERMINAL:
                if job["status"] != "succeeded":
                    raise RuntimeError(f"Background job {job_id} ended {job['status']}")
                record.update(attempts=job["attempts"], queued_to_terminal_s=returned - queued_at,
                              summary=job["summary"])
                break
            sleep(poll_seconds)
        else:
            raise TimeoutError(f"Timed out observing job {job_id}")
    return runs


def statistics(observations, intervals):
    complete = [(start, end) for start, end in observations
                if any(low <= start and end <= high for low, high in intervals)]
    eligible = sorted((end - start) * 1e3 for start, end in complete)
    elapsed = sum(end - start for start, end in intervals)
    if not eligible or not elapsed:
        return {"requests": 0, "observed_seconds": elapsed}
    events = sorted(event for start, end in complete for event in ((start, 1), (end, -1)))
    in_flight = peak = 0
    for _, delta in events:
        in_flight += delta
        peak = max(peak, in_flight)
    return {
        "requests": len(eligible),
        "peak_in_flight": peak,
        "observed_seconds": elapsed,
        "requests_per_second": len(eligible) / elapsed,
        "p50_ms": eligible[math.ceil(len(eligible) * 0.50) - 1],
        "p95_ms": eligible[math.ceil(len(eligible) * 0.95) - 1],
        "max_ms": eligible[-1],
    }


def read_stat(path):
    try:
        return Path(path).read_text().strip()
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        return None


def resources(named_groups):
    result = {}
    for label, group in named_groups.items():
        cpu = read_stat(group / "cpu.stat")
        cpu_values = dict(line.split() for line in cpu.splitlines()) if cpu else {}
        result[label] = {
            "usage_usec": int(cpu_values["usage_usec"]) if "usage_usec" in cpu_values else None,
            "memory_current_bytes": read_stat(group / "memory.current"),
            "memory_peak_bytes": read_stat(group / "memory.peak"),
            "cpu_limit": read_stat(group / "cpu.max"),
            "memory_limit": read_stat(group / "memory.max"),
        }
    return result


def resource_diff(start, end):
    result = {}
    for label, after in end.items():
        before = start[label]
        use = (after["usage_usec"], before["usage_usec"])
        result[label] = {
            "cpu_usage_usec": use[0] - use[1] if None not in use else None,
            "memory_current_at_start_bytes": before["memory_current_bytes"],
            "memory_current_at_end_bytes": after["memory_current_bytes"],
            "memory_lifetime_peak_bytes": after["memory_peak_bytes"],
            "cpu_limit": after["cpu_limit"],
            "memory_limit": after["memory_limit"],
        }
    return result


def process_resources(named_pids):
    result = {}
    ticks = os.sysconf("SC_CLK_TCK")
    for label, pid in named_pids.items():
        directory = Path("/proc") / str(pid)
        raw_stat = read_stat(directory / "stat")
        raw_status = read_stat(directory / "status")
        if not raw_stat or not raw_status:
            result[label] = None
            continue
        values = raw_stat.rsplit(")", 1)[1].split()
        status = dict(line.split(":", 1) for line in raw_status.splitlines() if ":" in line)
        result[label] = {
            "pid": pid,
            "process_and_waited_child_cpu_seconds": sum(int(values[i]) for i in range(11, 15)) / ticks,
            "process_rss": status.get("VmRSS", "").strip(),
            "process_lifetime_peak_rss": status.get("VmHWM", "").strip(),
        }
    return result


def process_diff(start, end):
    result = {}
    cpu = "process_and_waited_child_cpu_seconds"
    for label, after in end.items():
        before = start[label]
        if before is not None and after is not None:
            result[label] = {
                **after, cpu: after[cpu] - before[cpu],
                "process_rss_at_start": before["process_rss"],
            }
        else:
            result[label] = None
    return result


def tree_rss(pid, children, resident):
    seen = set()
    pending = [str(pid)]
    total = 0
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        total += resident.get(current, 0)
        pending.extend(children.get(current, ()))
    return total


def rss_sampler(pids, peaks):
    page_kib = os.sysconf("SC_PAGE_SIZE") // 1024

    def sample():
        if not pids:
            return
        children, resident = {}, {}
        # PPID is available in proc stat across service UIDs, where proc task
        # children lists can be inaccessible to the local benchmark client.
        with os.scandir("/proc") as processes:
            for process in processes:
                if not process.name.isdecimal():
                    continue
                raw = read_stat(Path(process.path) / "stat")
                if raw:
                    values = raw.rsplit(")", 1)[1].split()
                    children.setdefault(values[1], []).append(process.name)
                    resident[process.name] = int(values[21]) * page_kib
        for label, pid in pids.items():
            peaks[label] = max(peaks.get(label, 0), tree_rss(pid, children, resident))
    return sample


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5173")
    parser.add_argument("--family", choices=("wallachia", "transylvania", "olt"), default="olt")
    parser.add_argument("--method", choices=("mendelian", "alphapeel-linked"), default="mendelian")
    parser.add_argument("--idle-seconds", type=float, default=5)
    parser.add_argument("--job-count", type=int, default=1)
    parser.add_argument("--poll-ms", type=float, default=10)
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--min-overlap", type=int, default=100)
    parser.add_argument("--cgroup", action="append", default=[], metavar="LABEL=PATH",
                        help="optional cgroup v2 directory for a named service")
    parser.add_argument("--process", action="append", default=[], metavar="LABEL=PID",
                        help="optional local daemon PID for process RSS and CPU measurements")
    args = parser.parse_args()
    if min(args.idle_seconds, args.job_count, args.poll_ms, args.timeout, args.min_overlap) <= 0:
        parser.error("Durations and sample counts must be positive")
    origin = urlsplit(args.base_url)
    if origin.scheme not in ("http", "https") or not origin.hostname or origin.path not in ("", "/"):
        parser.error("Supply an HTTP origin with no path")
    groups = {"host_visible": Path("/sys/fs/cgroup")}
    groups.update((label, Path(path)) for label, path in (value.split("=", 1) for value in args.cgroup))
    pids = {label: int(pid) for label, pid in (value.split("=", 1) for value in args.process)}
    client = connection(origin)
    body = fetch(client, PEDIGREE)
    fixture = json.loads((ROOT / "fixtures" / "synthetic" / "pedigree.json").read_bytes())
    if json.loads(body) != fixture:
        raise RuntimeError("The idle pedigree response differs from the checked-in fixture")
    allowed = json.loads(fetch(client, f"{JOBS}/methods?family={args.family}"))["methods"]
    if args.method not in allowed:
        parser.error(f"{args.method} is unavailable for {args.family}")
    jobs = json.loads(fetch(client, JOBS))["jobs"]
    if any(job["status"] not in TERMINAL for job in jobs):
        raise RuntimeError("Wait for other work to finish before comparing idle and busy phases")

    idle_peaks, busy_peaks = {}, {}
    idle_sample, busy_sample = rss_sampler(pids, idle_peaks), rss_sampler(pids, busy_peaks)

    def idle_window():
        start = monotonic()
        while monotonic() < start + args.idle_seconds:
            idle_sample()
            sleep(max(0, min(0.1, start + args.idle_seconds - monotonic())))
        return [(start, monotonic())]

    idle_start = resources(groups)
    idle_process_start = process_resources(pids)
    started_at = datetime.now(timezone.utc).isoformat()
    idle_intervals, idle_reads = read_load(origin, body, idle_window)
    idle_process_end = process_resources(pids)
    idle_end = resources(groups)
    worker_start = resources(groups)
    worker_process_start = process_resources(pids)
    runs, active_reads = read_load(origin, body, lambda: active_intervals(
        client, args.family, args.method, args.job_count, args.poll_ms / 1000, args.timeout, busy_sample))
    worker_process_end = process_resources(pids)
    worker_end = resources(groups)
    client.close()
    windows = [window for run in runs for window in run.pop("intervals")]
    if len({run["id"] for run in runs}) != args.job_count or any(run["attempts"] != 1 for run in runs):
        raise RuntimeError("Each independent benchmark job must succeed on its own first attempt")
    cpu = read_stat("/proc/cpuinfo") or ""
    memory = read_stat("/proc/meminfo") or ""
    results = {
        "started_at": started_at,
        "origin": args.base_url,
        "family": args.family,
        "method": args.method,
        "reader_connections": READERS,
        "poll_ms": args.poll_ms,
        "platform": platform.platform(),
        "cpu_model": next((line.split(":", 1)[1].strip() for line in cpu.splitlines()
                           if line.startswith("model name")), None),
        "available_logical_cpus": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
        "host_memory": next((line.split(":", 1)[1].strip() for line in memory.splitlines()
                             if line.startswith("MemTotal:")), None),
        "fixture_persons": len(fixture["persons"]),
        "fixture_relationships": len(fixture["relationships"]),
        "pedigree_response_bytes": len(body),
        "idle": statistics(idle_reads, idle_intervals),
        "busy": statistics(active_reads, windows),
        "idle_resources": resource_diff(idle_start, idle_end),
        "busy_phase_resources": resource_diff(worker_start, worker_end),
        "idle_process_resources": process_diff(idle_process_start, idle_process_end),
        "busy_phase_process_resources": process_diff(worker_process_start, worker_process_end),
        "idle_sampled_process_tree_peak_rss_kib": idle_peaks,
        "busy_phase_sampled_process_tree_peak_rss_kib": busy_peaks,
        "jobs": runs,
    }
    print(json.dumps(results, indent=2))
    if results["busy"]["requests"] < args.min_overlap:
        parser.exit(1, f"Fewer than {args.min_overlap} reads fell strictly inside observed running windows. "
                    "Repeat with more jobs or a supported longer-running method.\n")


if __name__ == "__main__":
    main()
