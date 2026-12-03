# Pedigree reads during synthetic reconstruction

Run the benchmark against one local stack with its PostgreSQL instance, API, and worker ready. Reserve the queue for the benchmark while measuring.

```sh
python3 -B benchmarks/reconstruction_read_overlap.py \
  --base-url http://127.0.0.1:5173 --family olt --job-count 12
```

If the operator has configured the optional Olt linked AlphaPeel method, use the same command with `--method alphapeel-linked --job-count 1`. The benchmark queries capability before queuing a job. It requires at least 100 overlap reads by default. Keep the method, server address, image revisions, and measurement settings with the results.

Ten client threads issue sequential GETs on persistent HTTP connections. Both phases use the same synthetic pedigree and live server. The baseline measures five seconds with no active reconstruction. The second phase submits real jobs and polls their public status on a separate connection. A latency sample counts as overlapping only if its entire request fits between the receipt of the first observed `running` response and the start of a later poll that also observes `running`. Queue wait and terminal publication can occur outside these windows. All responses are verified byte-for-byte against the initial server response, which is independently checked against the committed pedigree fixture. Latencies include HTTP transfer and exclude the correctness comparison.

The output gives latency percentiles using the nearest-rank rule, request rates within the measured windows, full queue-to-succeeded times, and available cgroup resource counters. For separate service processes, pass `--process api=PID --process worker=PID` with local process IDs. Process CPU includes waited descendants. Process RSS and lifetime peak RSS describe the selected process itself. With readable cgroup v2 service directories, `--cgroup LABEL=PATH` reads usage and memory for the group. Resource deltas cover each full phase, including observation and queue wait. They use a wider interval than the strict overlap latency samples.
