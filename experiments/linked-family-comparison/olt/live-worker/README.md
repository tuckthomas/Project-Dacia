# Live linked AlphaPeel for the fictional Olt family

PRO-13 / WP-08 adds an operator-supplied linked method for the built-in Olt best-case cohort. The native Mendelian method has independent inputs and remains available through its own entry point. The optional adapter recomputes the study at runtime from the 86 observed relatives. The target’s genealogy node is present in the input pedigree. Target assays, validation masks, historical predictions, and simulated target genotypes stay outside the execution bundle.

## Operator setup

Supply a trusted local AlphaPeel 1.4.0 environment with Python 3.12.14, NumPy 2.2.6, Numba 0.61.2, and llvmlite 0.44.0. The external installation has its own licensing and dependency provenance. The setup checks the two reviewed AlphaPeel source modules against their expected digests and records a fingerprint of the interpreter binary and installed files for each pinned distribution. Setup uses the existing Olt observer preparation routine. It requires no package downloads and copies no engine material.

Use a private operator directory outside the repository. A persistent path lets the same launcher and bundle survive worker restarts. Run setup from the repository root.

```sh
private=/absolute/path/to/private/operator-prefix
mkdir -p -m 700 "$private"
python3 -B experiments/linked-family-comparison/olt/live-worker/setup.py \
  --engine-python /absolute/path/to/private/venv/bin/python \
  --install-dir "$private/install" > "$private/settings.json"
cat "$private/settings.json"
```

Pass the printed `DACIA_LINKED_OLT_EXECUTABLE` and `DACIA_LINKED_OLT_SHA256` values to the private worker process. Its job version is `olt-linked-v1:<launcher SHA-256>`. Server deployment controls those environment variables and the mounted paths. Clients select the built-in `olt` and `alphapeel-linked` method through the API.

The launcher contains the absolute prepared input directory path and its manifest digest. The private installation contains just the executable and observer bundle, which consists of the pedigree, catalog, manifest, and 22 map/genotype pairs. For each attempt, the worker checks and copies the launcher into a new mode-0700 directory owned by the worker. The source checkout, installation and interpreter directories are excluded from scratch. The launcher validates and copies every input before fitting. Its shebang starts the private interpreter directly in isolated mode without a shell. The worker user must be able to read the private installation and execute the interpreter. A container deployment needs access to the same absolute paths, including any interpreter symlink targets and matching native libraries, plus permission to execute its private temporary launcher.

## Runtime contract

The adapter runs inference when invoked without arguments. The only other invocation is `--check-install`. It loads the pinned runtime and validates the observer bundle with the same preparation path, then emits one JSON object containing `ready`, `method`, and `input_sha256` and exits without fitting. Both invocations use a fresh private working directory containing at most the staged executable. The adapter starts one interpreter process, restricts the numerical libraries to one thread, and uses that directory for all engine outputs and caches. The worker can kill that process and reclaim the entire directory. Successful inference emits one JSON object on stdout after all chromosomes have completed and all probabilities have been validated. A failed attempt exits nonzero and returns no result payload.

The JSON uses the native reconstruction envelope with `family` set to `olt`, `cohort` to `best_case`, `method` to `alphapeel-linked`, and `assembly` to `GRCh37/hg19`. The `input_sha256` covers the observer bundle manifest, including its input hashes. The `calls` array contains `marker_id`, integer `chromosome`, one-based `position`, `ref_allele`, `alt_allele`, `state`, and sorted unphased `alleles`. Each call adds `probabilities` in REF/REF, REF/ALT, ALT/ALT order. The `summary` reports `total`, `two_copy`, `one_copy`, `unresolved`, and `conflict` counts across all result markers. The linked method produces model posteriors and does not calculate native feasible-dosage sets.

The executable performs 22 independent chromosome fits in multilocus mode with the default founder phase heuristic, five peeling cycles, and six output decimal places. It resets all engine RNGs to seed 100 per chromosome, verifies the Haldane map transitions against the fixture catalog, and validates each probability triplet. A genotype posterior of at least 0.90 yields a two-copy model call. Otherwise an allele-presence probability of at least 0.90 can yield a one-copy call. Ties use the lower ALT dosage or REF for one copy. Other sites remain unresolved. These model posteriors have no human calibration. [Frozen Olt multilocus protocol](../multilocus/PROTOCOL.md)

## Local replay and held-out verification

To test the actual copied launcher as the worker does, use a fresh disposable directory for each attempt.

```sh
check=$(mktemp -d "$private/check.XXXXXXXX")
(cd "$check" && env -i PATH=/usr/bin:/bin LC_ALL=C "$private/install/run-olt-alpha" --check-install)

attempt=$(mktemp -d "$private/attempt.XXXXXXXX")
result="$private/$(basename "$attempt").json"
install -m 700 "$private/install/run-olt-alpha" "$attempt/run-olt-alpha"
(cd "$attempt" && env -i PATH=/usr/bin:/bin LC_ALL=C ./run-olt-alpha) > "$result"
python3 -B experiments/linked-family-comparison/olt/live-worker/verify.py "$result"
```

The verifier is separate from the runtime bundle. It compares freshly computed probabilities marker by marker to the frozen linked AlphaPeel panel, then opens the independent target comparison to re-score the original mask. The development replay matched all 2,464 stored probability triplets. At the 2,458 eligible sites it called 2,431 complete genotypes with 2,430 correct, made 26 correct one-copy calls, and left one unresolved. The host run took about 32 seconds and used about 220 MiB peak RSS. An isolated run in the existing worker image with read-only operator mounts and a private disposable directory emitted the same 410,590-byte result. The replay SHA-256 was `d0fc676a4b0eaf3d2a23d79f849e0fbe89328a3123bb11f3385ea7f5044869a9`. [Stored evidence](../multilocus/summary.json)

With the operator installation mounted and the app running, the optional browser check starts a fresh linked job from Elena's report, reloads the page, and verifies the displayed genotype probabilities against the downloaded result. Run it with the project's Playwright and Chromium installation.

```sh
DACIA_TEST_LINKED_WORKER=1 DACIA_RECONSTRUCTION_BASE_URL=http://127.0.0.1:5173 \
  python3 -B tests/web/test_reconstructions.py -v -k test_linked_worker
```
