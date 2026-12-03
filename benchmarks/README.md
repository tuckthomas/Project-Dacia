# Pedigree reads during synthetic reconstruction

Run the benchmark against one local stack with its PostgreSQL instance, API, and worker ready. Reserve the queue for the benchmark while measuring.

```sh
python3 -B benchmarks/reconstruction_read_overlap.py \
  --base-url http://127.0.0.1:5173 --family olt --job-count 12
```

If the operator has configured the optional Olt linked AlphaPeel method, use the same command with `--method alphapeel-linked --job-count 1`. The benchmark queries capability before queuing a job. It requires at least 100 overlap reads by default. Keep the method, server address, image revisions, and measurement settings with the results.

Ten client threads issue sequential GETs on persistent HTTP connections. Both phases use the same synthetic pedigree and live server. The baseline measures five seconds with no active reconstruction. The second phase submits real jobs and polls their public status on a separate connection. A latency sample counts as overlapping only if its entire request fits between the receipt of the first observed `running` response and the start of a later poll that also observes `running`. Queue wait and terminal publication can occur outside these windows. All responses are verified byte-for-byte against the initial server response, which is independently checked against the committed pedigree fixture. Latencies include HTTP transfer and exclude the correctness comparison.

The output gives latency percentiles using the nearest-rank rule, peak requests in flight, request rates within the measured windows, full queue-to-succeeded times, and available cgroup resource counters. For separate Linux service processes, pass `--process api=PID --process worker=PID` with local process IDs. Process CPU includes waited descendants. In addition to individual process RSS, the harness samples the sum of RSS across each process tree roughly every 100 ms. Shared pages may appear in more than one process's RSS. With readable cgroup v2 service directories, `--cgroup LABEL=PATH` reads usage and memory for the group. Resource measurements cover each full phase, including observation and queue wait. They use a wider interval than the strict overlap latency samples.

## Recorded Olt run

Both phases used the same running Compose stack at `127.0.0.1:5173`, with the client on the same Intel Xeon Platinum 8573C host. Linux showed five logical CPUs and the host-visible cgroup limited CPU to four cores and memory to 32 GiB. Docker 29.9.2 exposed the host-visible cgroup v2 counters without separate service cgroups. The worker used its final restart policy and 128 MiB temporary filesystem. No other jobs or builds were started during the measurement. [Machine-readable results](olt-linked-read-overlap-2026-12-03.json)

| Phase | Complete verified reads | Measured seconds | Peak reads in flight | p50 latency | p95 latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| No active job | 3,495 | 5.024 | 10 | 13.02 ms | 24.42 ms |
| While linked job was running | 17,894 | 31.768 | 10 | 16.06 ms | 30.91 ms |

The one fresh linked Olt job succeeded on its first attempt in 32.245 seconds, including queue wait and publication. The worker and its waited descendants used 26.31 CPU seconds, and the worker process tree peaked at about 239 MiB sampled RSS. Across service UIDs, the sampler enumerated Linux `/proc/*/stat` to follow parent PIDs and total resident pages. All 21,389 measured reads matched the live 24-person, 35-relationship synthetic pedigree byte for byte.

Two downloads of the completed artifact were byte-identical. Independent scoring matched all 2,464 posterior rows to the separate frozen study. The live result called 2,437 complete pairs, 26 one-copy sites and one unresolved site. On the 2,458 eligible held-out sites, 2,430 of 2,431 reported pairs and all 26 one-copy calls were correct. This was one same-host measurement on a synthetic workload. [Linked study protocol](../experiments/linked-family-comparison/olt/live-worker/README.md) · [Independent verification command](../tests/api_contract/README.md)
