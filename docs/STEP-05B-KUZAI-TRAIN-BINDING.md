#### **`KUZAI-TRAIN STEP 05B / OPT-IN READ-ONLY AGENT BINDING`**

The producer-side STEP 05A qualified a historical projection, not live training telemetry. This binding introduces the single-tool profile get_kuzai_train_status for KUZ-MINI only. It accepts empty arguments, reads a bounded root-owned 0644 snapshot from a protected canonical directory, rejects symlinks, writable or changing files, invalid schemas and digest mismatches. Other profiles and agent identities cannot use it. It cannot start, stop, approve, refresh or train anything.

The new offline root exporter reads five exact public report blobs from pinned KUZAI-TRAIN commit `57d9e6c547f86b97e230bd22c41a7be05eee4dfa`. Their SHA-256 and Git blob identities are independently checked; exact public report fixtures are stored under tests/fixtures/kuzai_train. No external producer, network, GPU, trainer or data access. The exporter refuses to overwrite a different existing snapshot; replacement requires separate verified backup and review. The projected state is historical; live training and resource states are UNKNOWN.

The agent telemetry, SQLite read-only exporter, PHP strict boundary and JavaScript renderer allowlist this new consultation event. The Monitor labels observed reads as historical, not proof of training state or authorization. Existing DEV-FLOW routes and schema version are unchanged. Existing services, control socket/daemon command allowlist, installer and production files are not changed in this step. No live agent call or deployment; the next step requires an explicitly approved controlled runtime binding and protected snapshot export, with backup and service validation. V87 remains prohibited.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
