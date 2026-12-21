# **`STEP 10E - Cross-profile qualification and monitor telemetry`**

Status: 10E-01 source inventory reviewed; FHC2 inventory report pending. 10E-02 CPU qualification submitted for review. V87 remains paused.

## **`Accepted evidence`**

- [10B historical GOGIT tool](../reports/assistant-results/history/KUZAI-AGENTS-10B-GOGIT-RUNTIME-004.json): 8/8 PASS.
- [10C historical scientific reports](../reports/assistant-results/history/KUZAI-AGENTS-10C-SCIENTIFIC-RUNTIME-001.json): 8/8 PASS.
- [10D observed CI status](../reports/assistant-results/history/KUZAI-AGENTS-10D-CI-RUNTIME-001.json): 10/10 PASS.
- [10A registry and security policy](STEP-10A-TOOLS.md) defines separate approved tool profiles. Existing reports are historical evidence, not proof of current runtime health.

## **`10E-01 source reconciliation and 10E-02 CPU gates`**

The last published GOGIT result is 10D-CI-RUNTIME-001. An installed 10E-01 FHC2 inventory is not yet available in GOGIT; no live closure is claimed. Source inspection identified that legacy profiles were not bound to agent identity inside the engine, although the daemon routes were fixed. Exact approved profile membership is now checked at construction and dispatch; agent identity is checked before any telemetry or model request. The shared arithmetic profile remains available to KUZ-AUDIT and KUZ-CI for the existing root-only synthetic qualification. Other profiles are bound to one agent.

Legacy readers reject unstable file metadata, invalid UTF-8, duplicate JSON keys and nonstandard JSON constants. Historical evidence is not subject to the live CI projection age limit. No permissions, network access or runtime operation are added.

The consolidated CPU test uses synthetic model replies, mocked fixed readers and a temporary SQLite database: 8 authorized identity/profile pairs, 13 forbidden pairs, 17 successful requests and 9 accepted tool calls in one batch, with exact MONITOR per-task counts. Separate cases check invalid profiles, foreign tools, missing snapshots, a simulated timeout, stale/future CI data, legacy file trust, and telemetry privacy. The existing real provenance and snapshot qualification tests remain independent. CPU success does not substitute for the FHC2 runtime gates.

## **`Proposed sequence`**

- 10E-01: read-only cross-profile inventory of the current installed version, existing tool identities, qualification producers, telemetry schema, MONITOR freshness and privacy boundary. Reconcile documentation and identify gaps without inference or service changes.
- 10E-02: implement consolidated synthetic qualification and CPU regression tests, covering approved positive and denied cross-profile cases, stale/missing snapshots, timeouts, exact request/tool/batch counts, and preservation of existing profiles. No direct source access or new privileges.
- 10E-03: review MONITOR metadata and display semantics. Clearly distinguish historical projections, fresh acquisition of observed CI status and UNKNOWN. Do not expose raw prompts/answers, raw CI snapshots, run detail, credentials, private data or misleading per-agent GPU attribution. Keep Apache DB read/write denied. Any new display or schema change requires CPU tests and separate review.
- 10E-04: authorized FHC2 qualification with preflight, timestamped SHA-256 backups, verified isolated database restore, real tool regression, fresh exact-batch MONITOR matches, unchanged model PID and numeric-only GOGIT report. Record backup evidence as separate verified indicators rather than inferring it from prior runtime reports.
- 10E-05: close STEP 10 only after all defined acceptance gates pass; synchronize documents and prepare next scope separately.

## **`Constraints and acceptance principles`**

No agent credentials, arbitrary paths/URLs, direct GitHub calls, shell, Git writes, dispatch, cancellation, rerun or approvals. A fresh acquisition is not proof of current HEAD or upstream CI success; UNKNOWN never means PASS. CI collection remains manual/root-side and bounded unless a separate refresh policy is explicitly authorized. Scientific reports preserve historical limitations, with V85 technical closure and V86 telemetry reserve. No new scientific run, training, BLIND, checkpoint access or V87 start. No llama.cpp restart. No live execution by this plan.

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
