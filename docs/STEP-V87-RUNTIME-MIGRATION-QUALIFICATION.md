# **`V87 - RUNTIME MIGRATION QUALIFICATION`**

#### **`STATUS - 2027-01-01`**

KUZAI-AGENTS remains operational with partial integration.

The migration package, maintenance guards and isolated transaction
controller are technically qualified. The production runtime was migrated and qualified on
FHC2 on 2027-01-01. The deferred transport and permanent worker were subsequently deployed and qualified on the same host. The overall status remains operational / partial integration.

---

#### **`QUALIFICATION RESULTS`**

| Control | Result |
| --- | --- |
| Real package checksums | 19/19 PASS |
| V87 regression tests on FHC2 | 80/80 PASS |
| Controller tests | 10/10 PASS |
| Recovery after injected exception | 7/7 PASS |
| Independent SIGKILL recovery | 7/7 PASS |
| Real package installation in isolated runtime | PASS |
| Persistent transaction journal | PASS |
| Independent process recovery | PASS |
| Idempotent recovery | PASS |
| Production runtime unchanged | PASS |
| Agents and Extensa PIDs unchanged during isolated qualification | PASS |
| Final production regression suite | 82/82 PASS |
| Production transaction and rollback protection | PASS |
| Live V87 KUZ-MINI consultation | PASS |
| Exact numeric response contract | PASS |
| V87 MONITOR batch and HTTP | PASS |
| Production SQLite integrity | PASS |
| Extensa PID unchanged during deployment | PASS |

---

#### **`IMPLEMENTATION`**

- `tools/v87_runtime_migration.py`: isolated migration primitives.
- `tools/v87_runtime_transaction.py`: locking, verified backups,
  persistent journal and independent recovery.
- `tools/v87_maintenance_guard.py`: protection of historical
  maintenance entrypoints.
- `tests/test_v87_runtime_transaction.py`: transaction qualification.
- `tests/test_v87_maintenance_guard.py`: maintenance guard regression.

Source commit:
`3509540e31570a58042b50ac29645dd931f5176e`.

The isolated transaction controller deliberately rejects production targets.
The separately authorized production controller is retained in
`tools/v87_production_deploy.py` as the deployment-specific implementation.
It is not a generic updater and must not be rerun on an already migrated runtime.

---

#### **`PINNED QUALIFICATION EVIDENCE`**

- [05B - Package qualification](https://github.com/Kusanagi8200/Mini-Kuzai/blob/37c1c268054855249ed3f4dc3c289569e09f36c4/reports/terminal/latest.txt)
- [05C - Controller qualification](https://github.com/Kusanagi8200/Mini-Kuzai/blob/97e30508be710d386fe36035cc91996af7b89023/reports/terminal/latest.txt)
- [05D - Real package integration](https://github.com/Kusanagi8200/Mini-Kuzai/blob/01a3391ba8855a3f926110b20ac54fb3d95d77e2/reports/terminal/latest.txt)
- [05E - Synchronization and regression](https://github.com/Kusanagi8200/Mini-Kuzai/blob/c703e79b0842c639bf73cf7591687db777ed53b3/reports/terminal/latest.txt)
- [05F - Source commit](https://github.com/Kusanagi8200/Mini-Kuzai/blob/e5e40999a14b858e9794533a8b6540b5ed3fede0/reports/terminal/latest.txt)

---

#### **`PRODUCTION DEPLOYMENT`**

The initial production attempt rejected Markdown formatting around
the correct numeric response and successfully restored all ten files.
An explicit JSON-path instruction passed 3/3 isolated live probes.
The corrected package was deployed with strict numeric validation,
verified SQLite backup and independent rollback supervision.

[Final production deployment receipt](https://github.com/Kusanagi8200/Mini-Kuzai/blob/4ae4636bafdd33d303ad4f38993b54b0a61d1a9d/reports/terminal/latest.txt).

---

#### **`DEFERRED RUNTIME AND WORKER - 2027-01-01`**

| Control | Result |
| --- | --- |
| Deferred transport / persistent receipt tests | 18/18 PASS |
| Automated worker focused CPU tests | 28/28 PASS |
| Live deferred three-agent batch | 3/3 PASS |
| Real model requests / accepted tool calls | 6 / 3 |
| Recovery after temporary worker SIGKILL | PASS |
| Duplicate execution | 0 |
| Permanent worker pause / resume | PASS |
| Automatic systemd batch and MONITOR | PASS |
| Extensa / main agent service PIDs unchanged | PASS |

- Transport source: [PR #85](https://github.com/Kusanagi8200/KUZAI-AGENTS/pull/85), merge commit `a0dd68dcc58d169c9c069dc198501bae701e2601`, CPU CI #295 and #296 PASS.
- Worker source: [PR #86](https://github.com/Kusanagi8200/KUZAI-AGENTS/pull/86), merge commit `197d37735e7f91acb425895794e435f37c253a2b`, CPU CI #297 and #298 PASS.
- [07D - Transport deployment](https://github.com/Kusanagi8200/Mini-Kuzai/blob/0f91e36f8e896eae29db11c237452049134c9cfc/reports/terminal/latest.txt).
- [07E - Real recovery and three-agent qualification](https://github.com/Kusanagi8200/Mini-Kuzai/blob/8be9d9c5d1024e089e244904b7c23b25a56d4bf4/reports/terminal/latest.txt).
- [07F - Worker tests](https://github.com/Kusanagi8200/Mini-Kuzai/blob/2f3d1487471d45c6e71b9e558ca0f33faf9ebea1/reports/terminal/latest.txt).
- [07H - Systemd deployment and automated real batch](https://github.com/Kusanagi8200/Mini-Kuzai/blob/acffba3d3d6f8f7461c87315d731401cd86f94ba/reports/terminal/latest.txt).

The deployed fixed V87 batch uses `gogit-audit`, `v87-result-audit` and `ci-status-audit`.
The root-only worker package is `/opt/kuzai-agents-deferred`; its independent
private queue is `/var/lib/kuzai-agents-deferred/queue.sqlite3`.
The nonprivileged inference daemon stores identity-bound receipts in
`/var/lib/kuzai-agents/deferred-receipts.sqlite3`.
`kuzai-agents-deferred.timer` is enabled and activates the one-shot worker
15 seconds after the preceding invocation becomes inactive.

The qualification simulated engine unavailability without stopping Extensa
and interrupted only a temporary worker after a real durable daemon receipt.
The receipt was reconciled without re-execution. An interrupted or uncertain
job without a verified receipt remains REVIEW_REQUIRED; no automatic replay.
The timer completes explicitly enqueued batches, does not create batches or
start Extensa, and uses an on-demand CI snapshot refresh with a bounded
retry interval. Operator pause blocks new claims, not an already running job.

The existing START/FINAL gate contract uses the historical `science-audit`
route rather than `v87-result-audit`. This V87 deferred batch must not be
substituted for the publication gate contract. A separate compatible binding
requires qualification; no publication is authorized by the worker.

---

#### **`REMAINING QUALIFICATION`**

1. Qualify the START/FINAL deferred-worker binding without weakening the existing authorization or historical evidence contract.
2. Qualify native Extensa reinstallation and broader interrupted-flow recovery.
3. Qualify load testing and final monitoring integration.
4. Reconcile Mini-Kuzai scientific execution gates.

---

#### **`AUTHORIZATION BOUNDARY`**

- ISOLATED_TRANSACTION_CONTROLLER_QUALIFIED=1
- CONTROLLER_REAL_PACKAGE_QUALIFIED=1
- PRODUCTION_TRANSACTION_QUALIFIED=1
- PRODUCTION_DEPLOYMENT_ENABLED=0
- RUNTIME_DEPLOYED=1
- DEFERRED_RUNTIME_DEPLOYED=1
- DEFERRED_WORKER_DEPLOYED=1
- DEFERRED_WORKER_AUTOMATED_BATCH_PASS=1
- DEFERRED_START_FINAL_BINDING_QUALIFIED=0
- AUTOMATIC_ENGINE_START=0
- TRAINING_STARTED=0
- BLIND_ACCESS=0

This document is the current migration qualification record.
Historical reports remain immutable. No deployment, service
interruption or scientific execution is authorized by publication.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2027`**
