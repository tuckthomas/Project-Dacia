# Optional local engine discovery

This WP-00 / PRO-5 prototype reports compatibility of separately supplied executables. Run it from the repository root on Linux with `/proc` mounted and Python 3.9 or later.

```sh
python3 engines/adapters/discover.py
python3 engines/adapters/discover.py --config /absolute/path/to/local-engines.json
python3 -B -m unittest discover -s engines/adapters -p 'test_discover.py' -v
```

Running with no configuration reports every registered candidate as `absent`. The core and synthetic demo start independently of this command. The committed registry blocks version probes for every real candidate. Tests exercise the subprocess contract with fictional executables and a private test registry.

## Operator configuration

Keep the configuration outside the repository. The UTF-8 JSON schema has two top-level fields. This is a complete empty configuration.

```json
{
  "schema_version": 1,
  "engines": {}
}
```

Each key in `engines` identifies a candidate in the [engine registry](../registry/engines.json). Every configured engine record has four fields.

| Field | Required value |
|---|---|
| `path` | Absolute path to a local, regular file that the current effective user can execute from its source mount. Configure the file directly when a launcher is installed through a symlink. |
| `sha256` | 64 hexadecimal characters. Record the digest of the trusted local artifact from its installation or build provenance. |
| `expected_version` | Exact nominal version expected for this installation. It must equal the registry’s reviewed version. |
| `acknowledge_local_rights` | JSON boolean. `true` acknowledges that the operator has permission to run the local version probe for this artifact. Project-level approval is a separate requirement. |

The command reads its registry from the checkout. The operator file supplies neither probe arguments nor authorization policy. A future reviewed `approved-local-discovery` record requires an exact nominal version, a fixed `--version` argument, a designated stdout or stderr stream, and its exact expected UTF-8 response. One final LF is optional. Each blocked record has a null probe and can be listed without inspecting or launching its configured executable.

## Discovery report

The command writes UTF-8 JSON to stdout. A completed report exits with code `0` and has `schema_version: 1` and an `engines` array. Each result contains the registry `id`, a `status`, and a machine-readable `reason`. Successful records also include the verified `sha256` and `version`. File paths, probe text, and environment values stay out of results.

| Status | Meaning and reason codes |
|---|---|
| `absent` | No entry was configured (`not_configured`), or a configured and eligible executable was missing (`executable_missing`). |
| `invalid` | The entry is malformed (`invalid_engine_config`), or its executable fails a type, access, mount, mode, or size check (`executable_unreadable`, `executable_access_denied`, `executable_noexec_mount`, `invalid_executable_mode`, `invalid_executable_size`). |
| `unverified` | Operator acknowledgment or registry review is pending (`operator_acknowledgment_required`, `license_review_required`), the artifact could not be verified (`executable_access_check_unavailable`, `sha256_mismatch`, `executable_snapshot_unavailable`), or the probe failed or exceeded its limits (`probe_failed`, `probe_timeout`, `probe_output_limit`). |
| `incompatible` | The configured version differs from the registry (`configured_version_mismatch`) or the successful probe returned different version text (`probe_version_mismatch`). |
| `compatible` | The reviewed local probe completed successfully and both digest and version checks matched (`version_and_sha256_verified`). This state describes local discovery only. Scientific validation, workflow activation and distribution each require separate approval. |

An unreadable or invalid whole configuration or registry exits with code `2` and writes `schema_version` plus `error` (`invalid_config` or `invalid_registry`). Each JSON document is capped at 64 KiB. Duplicate keys and unknown engine IDs in the operator file are rejected before any probe.

## Process and file boundaries

The command verifies effective execute access and the source mount flags against the opened file before copying. It then copies at most 256 MiB, hashes those bytes, and seals the Linux in-memory executable before launch through `/proc/self/fd`. This gives the version probe the verified bytes even if the original file changes. The operator supplies an executable that can report its version from this copied image. Installed scripts, library dependencies, and toolchains remain part of the reviewed local installation.

The probe uses fixed arguments directly under an empty temporary working directory with stdin closed and a minimal environment. It has a two-second subprocess deadline, a combined 16 KiB output limit, and process group cleanup. The CLI has no network client, package installer, or engine download support. Run only reviewed probes in an isolated local test environment. The subprocess safeguards alone provide no filesystem or network sandbox for the child.

The discovery file and report contain installation metadata only. Engine-specific scientific input and output files are the subject of later adapter contracts, including explicit formats, digests, coordinate and missing-state semantics, validated outputs, and a versioned run manifest. The worker does not consume discovery results or launch external tools through this prototype. The broader adapter inventory also includes snps, PLINK, bcftools/htslib, and an IBD candidate. AlphaPeel and GIGI/MORGAN remain experimental comparators.

[Engine protocol](../../docs/adr/ADR-006-engine-protocol.md) · [Distribution decision](../../docs/adr/ADR-011-distribution.md) · [WP-00 discovery register](../../docs/discovery.md)
