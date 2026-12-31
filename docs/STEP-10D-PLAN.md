# **`STEP 10D - Read-only CI status`**

Status: CLOSED / PASS (2026-12-21). All 10D-01 through 10D-05 accepted. Live qualification is documented below. No automatic collector timer or CI dispatch; V87 remains paused.

## **`Verified starting point`**

- STEP 10C live acceptance reports 8/8 PASS. At the start of 10D, KUZ-CI performed bounded arithmetic through existing profiles; there was no GitHub status tool or direct network access.
- The configured runtime account is unprivileged, with protected home/system, loopback-only IP access, credential environment removal and a root-only control socket. These existing controls must remain unchanged.
- The GitHub connector verified that the following four workflows are active as of 2026-12-21. These are inventory observations, not a guarantee of current CI success.

| Repository | Workflow | ID | Scope for future collection | Example observed run |
| --- | --- | --- | --- | --- |
| KUZAI-AGENTS | CPU CI | 461501780 | main push and repository PR runs separately | [50826390228](https://github.com/Kusanagi8200/KUZAI-AGENTS/actions/runs/50826390228) |
| KUZAI-AGENTS | Historical scientific provenance CPU | 461807972 | PR runs only | [50688753885](https://github.com/Kusanagi8200/KUZAI-AGENTS/actions/runs/50688753885) |
| Mini-Kuzai | Documentation CPU validation | 461771729 | PR runs only | [50826244163](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50826244163) |
| Mini-Kuzai | Public CPU Matrix | 452207833 | PR runs only, no manual dispatch | [50638253932](https://github.com/Kusanagi8200/Mini-Kuzai/actions/runs/50638253932) |

The connector returned repository-level run metadata and individual workflow identities. Workflow-specific run-list requests were not supported by this connector. Anonymous requests from FHC2 were untested at inventory time; the final runtime report now verifies the qualified snapshot from both repositories. No GitHub access credential in the agent runtime.

## **`Proposed trust boundary and data flow`**

[Design registry](../config/ci_status_registry.json) defines the fixed allowlist. The trusted collector outside the agent service uses fixed HTTPS GET requests to the public GitHub repository run-list endpoint, with system TLS verification, no redirects, no credentials, no ambient proxy credentials, no model-supplied values, three fixed query scopes (AGENTS main pushes, AGENTS pull requests and Mini-Kuzai pull requests), one bounded page of 30 runs per query, 10-second request timeout and 1 MiB response limit. Use a fixed User-Agent and do not persist or log raw API responses. No arbitrary URL, hostname, repository, branch, workflow or pagination parameters from the agent.

The collector validates repository identity and workflow ID, event, numeric run ID and attempt, commit SHA, timestamps and status/conclusion. Filter main push runs by exact head branch main. For PR observations, the latest matching repository-wide workflow/event in the bounded window is selected deterministically by created_at then run ID; this is not a particular PR, nor proof that a PR targets main. If a desired run is absent from the bounded page, report UNKNOWN rather than success. Distinguish the observation timestamp from the run timestamp and identity; no claim that a result qualifies the current branch HEAD.

Collect both repository responses in memory, then project only the five fixed observation keys and bounded scalar values. Include schema version and UTC acquisition timestamp. Each observation contains fixed key, workflow ID, event, observed run ID/attempt or null, head SHA (40 lowercase hex) or null, run creation/update timestamps or null, and classification. PASS requires a completed run with conclusion success. Known non-success terminal results remain NON_PASS; known nonterminal states remain PENDING; absent/unsupported/inconsistent results remain UNKNOWN. No raw branch names, PR titles, actor information, URLs, job logs, annotations, artifacts, output text or secrets in the snapshot. Reject duplicate keys, invalid types, over-limit payloads and future timestamps. Unknown never implies PASS.

Publish a bounded (32 KiB maximum) root-owned 0644 snapshot in a protected code directory via same-filesystem temporary file, fsync and atomic replacement. Runtime reads only the fixed path with strict schema, owner/mode and timestamp checks; maximum acquisition age 300 seconds, future timestamps rejected. Any fetch, identity, parse, integrity or publication failure must not present stale data as fresh. A later refresh must not silently reuse failed observations. Old completed runs remain historical observations even when fetched recently. No automatic refresh timer in 10D-01.

## **`Runtime contract`**

The new isolated KUZ-CI status profile exposes only get_github_ci_status with the empty object as its entire input. No arbitrary selection or refresh capability, no HTTP client, credentials, local GitHub CLI, shell, action dispatch, cancellation, rerun, approval or write. KUZ-AUDIT, KUZ-MINI and existing KUZ-CI arithmetic/orchestration profiles remain unchanged. The root-only administrative socket command ci-status-audit implements bounded synthetic qualification in code; it is qualified on FHC2 by the final report. The tool is unavailable in every pre-existing profile.

The new design explicitly excludes all scientific execution workflows, V87, training, BLIND, checkpoint access and private repositories. Public status evidence must not authorize any future execution.

## **`STEP 10D-02 implementation`**

- `tools/ci_status_projection.py`: fixed registry contract, strict duplicate-free JSON, bounded timestamps and IDs, workflow/event scoping, deterministic selection, minimized snapshot and freshness validation. Unsupported states are UNKNOWN; known status and conclusion are normalized to fixed enums or null, never copied as free text.
- `tools/export_ci_status.py`: standalone root/FHC2-only entry point; fixed direct HTTPS GET without proxy handling, credentials or redirects, system CA bundle, total acquisition deadline per request. A failed acquisition or malformed response publishes all UNKNOWN with collection_status ERROR and exits nonzero; no previous PASS is refreshed. An OK collection can still include UNKNOWN observations and is not an assertion that CI passed.
- Proposed snapshot path is `/opt/kuzai-agents/github-ci-status.json`. Same-directory atomic replacement, private lock, fsync, strict owner/mode and symlink checks, and verified SHA-256 backup of any prior snapshot. If publication/backup fails before replacement, the old bytes and timestamp remain until expiry; the command fails. A post-replacement filesystem error is not claimed to roll back. The future runtime reader must reject ERROR, invalid or expired snapshots.
- Automated CPU tests use synthetic responses and temporary files only. Real anonymous acquisition is qualified by the 10D-05 report. The registry now records RUNTIME_PROFILE_IMPLEMENTED, not live activation; no automatic refresh is enabled.

## **`STEP 10D-03 implementation`**

- Shared strict schema validation resides in the installed engine module; the collector imports only that contract, and the engine does not import the collector or its HTTPS transport. The existing four-file runtime deployment allowlist remains sufficient.
- The reader opens the fixed protected directory and file with no-follow flags, checks root ownership, root group, 0644 regular file, bounded size, stable metadata and strict JSON before accepting an OK acquisition no older than 300 seconds. Missing, stale, future, malformed or ERROR snapshots fail closed; UNKNOWN observations in a valid collection remain UNKNOWN.
- The isolated profile is restricted to KUZ-CI with empty arguments; no refresh, path, repository, branch or credential input. The root-only status audit checks the answer against the actual validated tool payload, exactly two model requests and one accepted tool, and rejects unavailable snapshots before inference. The private SQLite tool identity is preserved for subsequent MONITOR integration.
- CPU-only tests mock the local model and root file ownership and validate the negative cases. Live FHC2 qualification passed in 10D-05.

## **`STEP 10D-04 implementation`**

- MONITOR adds the exact approved tool name to its metadata allowlist; raw CI snapshots, run IDs, model prompts/answers and GitHub credentials are not exported by this change. The existing generic latest-tools display needs no PHP or JavaScript change.
- GOGIT public audit `tools/public-audits/ci_status_runtime.py` has a 300-second timeout and ten fixed boolean indicators: SNAPSHOT_PASS, ANSWER_PASS, REQUEST_COUNT_PASS, TOOL_COUNT_PASS, MONITOR_TOOL_PASS, MODEL_UNCHANGED, AGENT_UNCHANGED, ISOLATION_PASS, MONITOR_ISOLATION_PASS, QUALIFICATION_PASS.
- Require fresh validated acquisition evidence with at least one observed run from each repository (other observations may remain UNKNOWN), unchanged snapshot before/after, exact KUZ-CI batch, one accepted tool at turn 1, two successful requests and fresh MONITOR snapshot. Check Apache read-only isolation and both model and agent PIDs around the audit. Report technical qualification, not a blanket claim that upstream CI is PASS.
- CPU-only tests validate the private metadata projection, rejection of stale/wrong/duplicate batches, audit failures, numeric whitelist, timeout and shell syntax. No FHC2 or model execution occurs in these tests.

## **`Prepared grouped FHC2 qualification`**

`tools/qualify_ci_status.sh <approved-main-commit>` is prepared for later authorized execution from a clean synchronized main on FHC2. It verifies the installed units, creates a timestamped SHA-256 manifest of existing runtime, MONITOR and optional CI snapshot, verifies a consistent SQLite backup by isolated restore, then qualifies anonymous acquisition before modifying the deployed runtime. The native runtime maintenance handles its own update and rollback; only kuzai-agents may restart. MONITOR script replacement is atomic with separate verified rollback on installation or HTTP validation failure. If MONITOR rollback occurs after a successful runtime update, that runtime remains updated; no unsafe joint database restoration is attempted. If qualification fails, preserve the actual numeric GOGIT report and stop. A fresh acquisition immediately precedes qualification; no automatic timer, token, CI execution or llama.cpp restart. No live execution by 10D-04.

## **`Acceptance sequence (completed)`**

- 10D-02: implement standalone collector and strict projection, with mocked CPU tests for schema, scope, status mapping, ordering, limits, timeout, API errors, rate limit, stale/future timestamps, forbidden redirects/credentials and atomic rollback. Validate real anonymous read-only FHC2 access separately before integration; if blocked, stop and review, never grant agent credentials.
- 10D-03: implement isolated KUZ-CI status profile, strict snapshot reader and negative tests for other agents and inputs. Preserve existing tools and loopback sandbox.
- 10D-04: integrate named-tool telemetry and numeric-only GOGIT audit, with fresh matching batch and no private data.
- 10D-05: FHC2 preflight, SHA-256 backups, CPU CI, live read-only qualification and unchanged model PID. Close only with verified evidence.

## **`STEP 10D-05 live acceptance`**

[Immutable GOGIT report](../reports/assistant-results/history/KUZAI-AGENTS-10D-CI-RUNTIME-001.json), 2026-12-21 15:23:07 UTC. Report Git blob `68374065f8d98e36ec6e8ad23a4a630fa2116450`. Producer SHA-256 `56b4245d4c2fee7a9586c5ed4491648358c5603491f987157ae5be6c26f729a6` was independently matched to the versioned audit.

| Indicator | Result |
| --- | --- |
| SNAPSHOT_PASS | PASS |
| ANSWER_PASS | PASS |
| REQUEST_COUNT_PASS | PASS |
| TOOL_COUNT_PASS | PASS |
| MONITOR_TOOL_PASS | PASS |
| MODEL_UNCHANGED | PASS |
| AGENT_UNCHANGED | PASS |
| ISOLATION_PASS | PASS |
| MONITOR_ISOLATION_PASS | PASS |
| QUALIFICATION_PASS | PASS |

Qualification verifies a valid fresh snapshot with observed runs from both public repositories, exact KUZ-CI answer against the tool result, two requests, one accepted tool event and fresh matching MONITOR batch. It verifies isolation and unchanged model and agent PIDs during the audit, not the earlier deployment period. It does not encode the backup manifests or independently prove their prior verification. It does not guarantee every upstream CI run passed or authorize execution. No new Mini-Kuzai scientific execution, training, BLIND or V87 start.

[STEP 10E](STEP-10E-PLAN.md) is prepared, not started.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2027`**
