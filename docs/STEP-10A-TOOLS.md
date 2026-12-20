# **`STEP 10A - Agent tool inventory`**

## **`Existing registry`**

| Agent / profile | Tool | Input | Source |
| --- | --- | --- | --- |
| KUZ-AUDIT | get_public_audit | Empty object | Fixed root-owned historical audit snapshot |
| KUZ-MINI | get_mini_kuzai_v86 | Empty object | Fixed root-owned historical V86 snapshot |
| KUZ-CI arithmetic | add_numbers, multiply_numbers | Two bounded integers | Pure computation |
| KUZ-CI orchestration | add_numbers | Two bounded integers | Pure computation |

The current engine accepts explicit profiles; identity-to-profile enforcement must be tested at the daemon boundary. No dynamic GitHub access exists.

## **`Security policy`**

Default deny. No arbitrary URL, path, command, credential, shell, Git write, CI dispatch, training, checkpoint or BLIND access. Reject duplicate JSON keys, unknown fields, wrong types and out-of-range values. Keep the unprivileged runtime isolated. Root-side acquisition is separate from inference; only approved public numerical projections may cross the boundary. Require source identity, pinned revision, producer SHA-256 verification, bounded schema, atomic publication and freshness policy. Missing or invalid data fails closed. Historical reports are immutable and must not be presented as live state. No private prompts or responses in public telemetry.

## **`STEP 10B proposal`**

Implement a separate trusted exporter for approved public GOGIT reports, with fixed repository and report selectors, bounded reads, provenance verification and atomic local snapshots. Add a dedicated no-argument read-only tool only after synthetic CPU tests and explicit profile isolation tests. No network or credentials in the agent process. Distinguish stale, unavailable and invalid data. No deployment until CI and backup verification pass.

STEP 10C historical scientific reports; STEP 10D read-only CI status; STEP 10E qualification and monitor telemetry. V87 remains paused.

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
