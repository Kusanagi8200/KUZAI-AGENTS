# **`STEP 10E - Cross-profile qualification and monitor telemetry`**

Status: 10E-01 through 10E-04 technically accepted by consolidated live qualification; 10E-05 documentation closure. V87 remains paused.

## **`Accepted evidence`**

- [10B historical GOGIT tool](../reports/assistant-results/history/KUZAI-AGENTS-10B-GOGIT-RUNTIME-004.json): 8/8 PASS.
- [10C historical scientific reports](../reports/assistant-results/history/KUZAI-AGENTS-10C-SCIENTIFIC-RUNTIME-001.json): 8/8 PASS.
- [10D observed CI status](../reports/assistant-results/history/KUZAI-AGENTS-10D-CI-RUNTIME-001.json): 10/10 PASS.
- [10A registry and security policy](STEP-10A-TOOLS.md) defines separate approved tool profiles. Existing reports are historical evidence, not proof of current runtime health.

## **`10E-01 source reconciliation and 10E-02 CPU gates`**

The last published GOGIT result is 10D-CI-RUNTIME-001. An installed 10E-01 FHC2 inventory is not yet available in GOGIT; no live closure is claimed. Source inspection identified that legacy profiles were not bound to agent identity inside the engine, although the daemon routes were fixed. Exact approved profile membership is now checked at construction and dispatch; agent identity is checked before any telemetry or model request. The shared arithmetic profile remains available to KUZ-AUDIT and KUZ-CI for the existing root-only synthetic qualification. Other profiles are bound to one agent.

Legacy readers reject unstable file metadata, invalid UTF-8, duplicate JSON keys and nonstandard JSON constants. Historical evidence is not subject to the live CI projection age limit. No permissions, network access or runtime operation are added.

The consolidated CPU test uses synthetic model replies, mocked fixed readers and a temporary SQLite database: 8 authorized identity/profile pairs, 13 forbidden pairs, 17 successful requests and 9 accepted tool calls in one batch, with exact MONITOR per-task counts. Separate cases check invalid profiles, foreign tools, missing snapshots, a simulated timeout, stale/future CI data, legacy file trust, and telemetry privacy. The existing real provenance and snapshot qualification tests remain independent. CPU success does not substitute for the FHC2 runtime gates.

## **`10E-03 MONITOR boundary and display`**

The PHP collector previously returned the entire decoded snapshot after a minimal schema/age check. It now requires the existing exact schema version 1 and bounded metadata fields, typed values, approved agent/tool/status enums, opaque task/batch identifiers, unique tasks/turns, and matching tool request turns. Any unexpected structure, stale/future generation time, invalid identifier, unlisted text or oversized payload fails closed. No task prompts, responses, raw CI data or credentials are accepted. Output remains metadata-only; no SQLite access is introduced in Apache.

The renderer shows MONITOR snapshot age, distinct historical projection labels, local arithmetic, and observed CI status with present source freshness unknown and no inference about HEAD. Tool acceptance is not upstream PASS; unknown tools are explicitly unclassified. No per-agent GPU attribution, additional privileges, refresh or inference. Existing snapshot schema and SQLite exporter are unchanged. The renderer upgrade helper requires an exact previous renderer and single existing call site, leaves unrelated page bytes untouched, and refuses changed or already-upgraded input.

The CPU workflow requires PHP CLI and Node, validates syntax and exercises the real SQLite exporter through PHP and JavaScript with fresh, stale, future, malformed, oversized and unexpected-field cases, rejected/UNKNOWN labels and deterministic upgrade. FHC2 deployment, SHA-256 backups, installed inventory and real qualification are reserved for 10E-04.

## **`10E-04 grouped deployment and live qualification`**

The root-only FHC2 deployment entry point is `python3 -B tools/cross_profile_deploy.py --approved <reviewed-main-commit>`. It requires a clean synchronized main, the exact approved earlier installed runtime and renderer, matching systemd units, an active model and agent, idle tasks, private SQLite integrity, existing historical snapshots, Apache isolation and HTTP. Unknown installed modifications stop the procedure before deployment.

A timestamped private backup includes all existing runtime code, MONITOR exporter, index, PHP collector, CI projection and an online SQLite backup; all files and the deployment receipt are covered by SHA-256. The isolated SQLite restore is verified before writes and again in the audit. Only the agent service is stopped and started for the engine update; the model, Apache and exporter timer are not restarted. The new renderer replaces only exact old bytes. The manual anonymous CI projection is refreshed once before the audit.

The audit reuses five existing root-only control routes, CI first for freshness: ci-status-audit, selftest, orchestrate, gogit-audit and science-audit. They cover eight identity/profile pairs, all seven tool names, 17 requests and nine accepted tool calls. Each returned batch is checked against the real SQLite projection and fresh MONITOR, with exact agent, time, turn, name and status matches. PHP availability, HTTP, sandbox and model/agent process invariants are verified. No raw replies or identifiers appear in the report.

The numeric GOGIT audit publishes `KUZAI-AGENTS-10E-CROSS-PROFILE-RUNTIME-001` with 18 required boolean indicators. Any failed indicator or publication error stops deployment and attempts rollback using the verified backup; live SQLite is never overwritten, preserving all telemetry. A still-running task blocks immediate rollback; once idle, an authorized administrator may run `python3 -B tools/cross_profile_deploy.py --rollback /root/KUZAI-AGENTS-backups/<exact-backup>`. After a publication error verify Git status and remote history before retrying; never overwrite an existing report. A stale historical CI snapshot restored during rollback is not evidence of fresh CI status.

No FHC2 execution or final closure is implied by CPU tests. Do not run competing maintenance or agent qualification during the transaction. No V87, training, BLIND access, llama.cpp restart or changes to model configuration.

## **`Proposed sequence`**

- 10E-01: read-only cross-profile inventory of the current installed version, existing tool identities, qualification producers, telemetry schema, MONITOR freshness and privacy boundary. Reconcile documentation and identify gaps without inference or service changes.
- 10E-02: implement consolidated synthetic qualification and CPU regression tests, covering approved positive and denied cross-profile cases, stale/missing snapshots, timeouts, exact request/tool/batch counts, and preservation of existing profiles. No direct source access or new privileges.
- 10E-03: review MONITOR metadata and display semantics. Clearly distinguish historical projections, fresh acquisition of observed CI status and UNKNOWN. Do not expose raw prompts/answers, raw CI snapshots, run detail, credentials, private data or misleading per-agent GPU attribution. Keep Apache DB read/write denied. Any new display or schema change requires CPU tests and separate review.
- 10E-04: authorized FHC2 qualification with preflight, timestamped SHA-256 backups, verified isolated database restore, real tool regression, fresh exact-batch MONITOR matches, unchanged model PID and numeric-only GOGIT report. Record backup evidence as separate verified indicators rather than inferring it from prior runtime reports.
- 10E-05: close STEP 10 only after all defined acceptance gates pass; synchronize documents and prepare next scope separately.

## **`Constraints and acceptance principles`**

No agent credentials, arbitrary paths/URLs, direct GitHub calls, shell, Git writes, dispatch, cancellation, rerun or approvals. A fresh acquisition is not proof of current HEAD or upstream CI success; UNKNOWN never means PASS. CI collection remains manual/root-side and bounded unless a separate refresh policy is explicitly authorized. Scientific reports preserve historical limitations, with V85 technical closure and V86 telemetry reserve. No new scientific run, training, BLIND, checkpoint access or V87 start. No llama.cpp restart. No live execution by this plan.

## **`Final acceptance`**

[Live report](../reports/assistant-results/history/KUZAI-AGENTS-10E-CROSS-PROFILE-RUNTIME-001.json): 18/18 PASS. [CPU CI #191](https://github.com/Kusanagi8200/KUZAI-AGENTS/actions/runs/50841990039): success. STEP 11 is not started. Historical limitations remain unchanged.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
