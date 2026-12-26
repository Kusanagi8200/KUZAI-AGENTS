# **`STEP 10C - Historical scientific reports`**

Status: CLOSED / PASS (2026-12-21). V87 remains paused.

## **`Scope and implementation`**

- 10C-01/02: inventory and explicit allowlist of five immutable public reports from V84 through V86; [registry](../config/scientific_history_registry.json) pins report Git blobs, SHA-256 digests and three producer hashes.
- 10C-03: root-side bounded projection checks V85 technical closure provenance and the V86 execution/review/final chain before atomic publication. FHC2 snapshot: 5,177 bytes, SHA-256 `06ea4beb5684fa8db0a5d2b6f4fd9ab9dfaf6b79049735c60429714a7190b23c`.
- 10C-04: isolated KUZ-MINI scientific profile exposes only `get_mini_kuzai_scientific_history` (empty object); pinned snapshot digest, fail-closed validation; existing tools remain available in their designated profiles.
- 10C-05: named tool telemetry in KUZAI-MONITOR, numeric-only GOGIT audit.
- 10C-06: corrected live audit reader (PR #45), bounded GOGIT timeout of 480 seconds for this audit only (PR #46), FHC2 live qualification.

## **`Acceptance evidence`**

[Live GOGIT report](../reports/assistant-results/history/KUZAI-AGENTS-10C-SCIENTIFIC-RUNTIME-001.json), 2026-12-21 14:45:56 UTC: all eight indicators equal 1.

| Indicator | Result |
| --- | --- |
| SNAPSHOT_PASS | PASS |
| ANSWER_PASS | PASS |
| REQUEST_COUNT_PASS | PASS |
| TOOL_COUNT_PASS | PASS |
| MONITOR_TOOL_PASS | PASS |
| MODEL_UNCHANGED | PASS |
| ISOLATION_PASS | PASS |
| QUALIFICATION_PASS | PASS |

Report Git blob: `642d62aa953f2bb44e4e053f7d78e82335306946`. The report producer SHA-256 matches the current audit file. Live checks confirm the expected five-report answer, two requests, one tool invocation, matching fresh KUZ-MINI telemetry, and runtime isolation. This is technical qualification of an agent tool, not a new Mini-Kuzai scientific execution or broad scientific interpretation benchmark.

## **`Security and limitations`**

No raw datasets, BLIND, checkpoints, training, arbitrary paths or URLs, credentials, direct GitHub access or CI dispatch. Historical reports are not current project state. V85 closure remains technical-only; V86 retains the accepted peak-memory telemetry reservation and incomplete semantic validation. No new scientific run, no llama.cpp restart during the qualified audit and no V87 authorization. The live report does not independently encode the earlier deployment backup results.

## **`Next step`**

STEP 10D: read-only CI status, subject to separate explicit authorization and security qualification. V87 remains paused.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
