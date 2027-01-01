#### **`KUZAI-AGENTS`**

[![GITHUB](https://img.shields.io/badge/GITHUB-555555?style=flat-square&logo=github&logoColor=white)](https://github.com/Kusanagi8200/KUZAI-AGENTS)&#8202;![KUZAI-AGENTS](https://img.shields.io/badge/KUZAI--AGENTS-FFFFFF?style=flat-square)&#8202;![PYTHON](https://img.shields.io/badge/PYTHON-2EA043?style=flat-square)&#8202;![EXTENSA](https://img.shields.io/badge/EXTENSA-v0.8.2-2EA043?style=flat-square)&#8202;![QWEN4-35B-A3B](https://img.shields.io/badge/QWEN4--35B--A3B-NVFP4-2EA043?style=flat-square)&#8202;![CUDA](https://img.shields.io/badge/CUDA-2EA043?style=flat-square)&#8202;![GOGIT](https://img.shields.io/badge/GOGIT-2EA043?style=flat-square)&#8202;![GITHUB ACTIONS](https://img.shields.io/badge/GITHUB%20ACTIONS-2EA043?style=flat-square)&#8202;![SELF-HOSTED](https://img.shields.io/badge/SELF--HOSTED-555555?style=flat-square)&#8202;![STEP 04](https://img.shields.io/badge/STEP%2004-DONE-D73A49?style=flat-square)&#8202;![STEP 05](https://img.shields.io/badge/STEP%2005-DONE-2EA043?style=flat-square)&#8202;![STEP 06](https://img.shields.io/badge/STEP%2006-DONE-2EA043?style=flat-square)

KUZAI-AGENTS is the self-hosted Python orchestration framework of THE KUZ NETWORK. It connects supervised local agents to the shared KUZ-TENSA inference service, powered by Extensa v0.8.2 and Qwen4-35B-A3B NVFP4.

The framework supports bounded tool execution, REST and SSE streaming, repository audits, CI analysis, persistent SQLite telemetry and operator-controlled technical workflows. Scientific decisions, training and publication remain subject to explicit authorization.

**BUILD LOCAL. KEEP CONTROL. OWN THE STACK.**

<p align="center">
  <img src="KUZ-AGENTS.png" alt="KUZAI-AGENTS - local agent orchestration architecture" width="100%">
</p>


---

#### **`TABLE OF CONTENTS`**

Select a section to expand or collapse its contents. All sections are closed by default.

<details>
<summary><strong><code>V87 - RUNTIME MIGRATION QUALIFICATION</code></strong></summary>

**STATUS: OPERATIONAL / PARTIAL INTEGRATION**

The V87 runtime migration package and isolated transaction controller
were qualified on FHC2 on 2027-01-01. The 80-test V87 regression suite
passed, including exception recovery, SIGKILL recovery and independent
process restoration of the real migration package.

- [V87 qualification and remaining work](docs/STEP-V87-RUNTIME-MIGRATION-QUALIFICATION.md).
- Production migration completed on FHC2 on 2027-01-01. Live KUZ-MINI consultation and MONITOR telemetry passed.
- [Production deployment receipt](https://github.com/Kusanagi8200/Mini-Kuzai/blob/4ae4636bafdd33d303ad4f38993b54b0a61d1a9d/reports/terminal/latest.txt). Further migrations require explicit authorization.
- Deferred three-agent transport, persistent receipt recovery and the permanent systemd worker are deployed and qualified on FHC2 (28/28 focused CPU tests; three real automated tasks, six model requests, three tool calls, zero duplicate executions).
- [Automated worker qualification](https://github.com/Kusanagi8200/Mini-Kuzai/blob/acffba3d3d6f8f7461c87315d731401cd86f94ba/reports/terminal/latest.txt) (PASS, 2027-01-01). The worker does not create batches or start Extensa. Its CI snapshot refresh is demand-driven and bounded.
- Native Extensa reinstallation, load testing and connection to the separately authorized START/FINAL gates remain pending.
- No training or BLIND access is authorized.

</details>


<details>
<summary><strong><code>PROJECT STATUS - 2026-12-22</code></strong></summary>

---

#### **`PROJECT STATUS - 2026-12-22`**

**STEP 05 complete - Qwen3.5 production inference qualified. STEP 06 complete - synthetic agent engine, streaming and persistent telemetry accepted. STEP 07 complete; STEP 08A public-report reader and STEP 08B regression accepted. STEP 08C Mini-Kuzai V86 read-only integration accepted. STEP 09A bounded orchestration accepted twice. STEP 09B monitor technically accepted.**

STEP 10E passed 18/18 checks ([GOGIT](https://github.com/Kusanagi8200/KUZAI-AGENTS/blob/main/reports/assistant-results/history/KUZAI-AGENTS-10E-CROSS-PROFILE-RUNTIME-001.json)); STEP 11 components and STEP 12 START/FINAL technical runtime gates are qualified ([STEP 12-03E](https://github.com/Kusanagi8200/KUZAI-AGENTS/blob/main/reports/assistant-results/history/KUZAI-AGENTS-12-03E-INTEGRATION-001.json)). INTEGRATION_PASS=1; LINKEDIN_LIVE_HEADER_VERIFIED=0; FULL_AUTOMATIC_CLOSURE=0. No new authorized START/FINAL publication was exercised.

KUZAI-AGENTS is an independent research and development project for controlled local AI agents. Its goal is to automate technical audits, CI analysis and documentation, then progressively introduce supervised development workflows. It is designed to complement Mini-Kuzai without changing its scientific protocol or starting V87.


</details>

<details>
<summary><strong><code>ARCHITECTURE</code></strong></summary>

---

#### **`ARCHITECTURE`**

- FHC2: local Python orchestration and GPU inference through the shared Extensa v0.8.2 service (`kuz-tensa.service`).
- Model: Qwen4-35B-A3B NVFP4, DFlash2 speculative decoding and INT8 KV cache; OpenAI-compatible loopback API at `127.0.0.1:8087`, 16,384-token production context and 131,072-token experimental qualification.
- Agent REST and SSE tool execution qualified against Extensa. No automatic fallback; see [shared inference architecture](INFERENCE-ARCHITECTURE.md).
- GitHub Actions: CPU-based automated tests and technical checks.
- GOGIT: independent, allowlisted public audit reporting, with verified backups and Git publication.
- Prototype: SQLite task state, structured synthetic tool contracts; isolated unprivileged agent runtime is deployed; root-only START and FINAL technical authorization gates are installed; full automatic closure remains unqualified.

No paid AI subscription is required. The initial prototype used pure arithmetic tools; later dedicated read-only report, scientific-history and CI-status profiles are qualified. Unrestricted repository access and publication remain gated.


</details>

<details>
<summary><strong><code>VALIDATED INSTALLATION</code></strong></summary>

---

#### **`VALIDATED INSTALLATION`**

| Component | Status |
| --- | --- |
| FHC2 Ubuntu 24.04.5 LTS, Intel i9-13900H, 32 GB RAM, RTX 5060 Laptop 8 GB | Validated |
| Python 3.12.3, isolated virtual environment, SQLite 3.45.1 | Validated |
| Historical llama.cpp API health and model discovery (pre-migration) | Validated |
| Git repository and main branch synchronization | Validated at STEP 04W before this documentation update |
| GitHub Actions CPU CI | Passed for publisher commit |
| GOGIT dry-run, publication and independent remote retrieval | Passed |
| Model tool calling | Passed synthetic single and sequential tool probes |
| Native output capacity | 22994 input + 8192 output tokens, no truncation; 1573 MiB minimum free VRAM |
| Agent prototype | Historical STEP 06A: 2 agents, 2 successful tasks, 5 requests, 3 accepted tools, 2838 tokens; subsequent runtime isolation accepted |


</details>

<details>
<summary><strong><code>INSTALLATION AND LOCAL CHECKS</code></strong></summary>

---

#### **`INSTALLATION AND LOCAL CHECKS`**

On a Linux development host with Git and Python 3.12 (including venv support):

```bash
git clone https://github.com/Kusanagi8200/KUZAI-AGENTS.git
cd KUZAI-AGENTS
python3.12 -m venv .venv
.venv/bin/python -B -m unittest discover -s tests -v
.venv/bin/python -B tools/public-audits/gogit_selftest.py
```

The current reporting foundation uses the Python standard library. The production publisher currently targets the canonical repository and an FHC2-specific backup location; it is not a portable installer or an agent service.


</details>

<details>
<summary><strong><code>REPOSITORY LAYOUT</code></strong></summary>

---

#### **`REPOSITORY LAYOUT`**

| Path | Purpose |
| --- | --- |
| `core/agent_engine.py` | Bounded local synthetic agent loop and strict tool dispatch |
| `core/agent_telemetry.py` | Private SQLite WAL task, request and tool-event metadata |
| `core/public_metrics.py` | Strict numeric metric validation |
| `core/public_report.py` | Structured JSON reports and producer SHA-256 |
| `core/report_storage.py` | Verified backups and duplicate checks |
| `core/git_transaction.py` | Repository identity, synchronization and staging gates |
| `tools/gogit_public.py` | Allowlisted audit execution and dry-run |
| `tools/gogit_publish.py` | Explicitly authorized publication |
| `tools/public-audits/` | Approved audit producers |
| `tests/` | Persistent unit tests |
| `.github/workflows/ci.yml` | CPU CI |
| `reports/assistant-results/` | Latest public reports and historical records |


</details>

<details>
<summary><strong><code>GOGIT WORKFLOW</code></strong></summary>

---

#### **`GOGIT WORKFLOW`**

GOGIT executes approved, versioned audits, validates bounded numeric metrics, generates JSON and text reports, preserves historical STEP IDs, verifies backups, restricts staged files and checks local/remote synchronization. Concurrent publisher executions are rejected.

Dry-run from a clean, synchronized main branch:

```bash
.venv/bin/python -B tools/gogit_public.py \
  --step KUZAI-AGENTS-DRYRUN-001 \
  --audit tools/public-audits/gogit_selftest.py \
  --dry-run
```

Publication requires explicit authorization and a unique STEP ID. Agents must not receive the publisher's privileged credentials.

- [Latest JSON report](reports/assistant-results/latest.json)
- [Latest text report](reports/assistant-results/latest.txt)
- [Report history](reports/assistant-results/history/)
- [First successful publication](reports/assistant-results/history/KUZAI-AGENTS-04U-FIRST-PUBLICATION-001.json)
- [Validated publisher CI run](https://github.com/Kusanagi8200/KUZAI-AGENTS/actions/runs/50645570263)

Milestones: foundation commit `8acb092`, publisher commit `727370e`, first report commit `5519627`. The first report was independently retrieved from GitHub; latest and historical blobs matched.


</details>

<details>
<summary><strong><code>PLANNED AGENTS</code></strong></summary>

---

#### **`PLANNED AGENTS`**

| Agent | Intended role |
| --- | --- |
| KUZ-AUDIT | Read-only technical audits |
| KUZ-CI | CI and test-result analysis |
| KUZ-DOC | Documentation proposals |
| KUZ-DEV | Supervised code-change proposals |
| KUZ-REVIEW | Independent change review |
| KUZ-ORCHESTRATOR | Task routing and approval gates |


</details>

<details>
<summary><strong><code>STEP 05 QUALIFICATION</code></strong></summary>

---

#### **`STEP 05 QUALIFICATION`**

- [Production service and natural chat completion](reports/assistant-results/history/KUZAI-AGENTS-05N-PRODUCTION-001.json): 7978 generated tokens, 36.62 tokens/s, 1573 MiB minimum free VRAM. Natural generation ended before the requested cap.
- [Native capacity probe](reports/assistant-results/history/KUZAI-AGENTS-05N-NATIVE-CAPACITY-001.json): 22994 input and 8192 generated tokens, no truncation; forced continuation only in the synthetic probe.
- [Sequential tools](reports/assistant-results/history/KUZAI-AGENTS-05N-MULTITOOLS-001.json) and [streaming](reports/assistant-results/history/KUZAI-AGENTS-05N-STREAMING-001.json): passed; first visible fragment 160 ms.


</details>

<details>
<summary><strong><code>STEP 06 PROTOTYPE TELEMETRY</code></strong></summary>

---

#### **`STEP 06 PROTOTYPE TELEMETRY`**

- [STEP 06A live audit](reports/assistant-results/history/KUZAI-AGENTS-06A-ENGINE-LIVE-001.json): 2 agents, 5 requests, 3 accepted tools, 2717 input and 121 output tokens, 4071 ms cumulative request time, 88 ms client CPU time.
- STEP 06B adds persistent SQLite WAL under ignored `runtime/telemetry/agents.sqlite3`, owner-only permissions, collection IDs, streaming tool-call assembly, distinct first-fragment / first-visible metrics and bounded background CPU, RAM and GPU samples.
- System samples are correlated by collection ID, not attributed to an individual agent. The database is a controlled synthetic test runtime, not the future unprivileged production database. No raw prompts, responses or arguments are retained by the prototype.
- Existing incompatible database schemas require reviewed migration; no automatic destructive migration or retention deletion is performed.


</details>

<details>
<summary><strong><code>STEP 07 ISOLATED RUNTIME</code></strong></summary>

---

#### **`STEP 07 ISOLATED RUNTIME`**

- [STEP 06B live audit](reports/assistant-results/history/KUZAI-AGENTS-06B-RUNTIME-TELEMETRY-001.json): 5/5 streaming requests, TTFT 102 to 558 ms, 5 global GPU samples, 1571 MiB minimum free VRAM, zero sampler errors.
- Proposed service: `kuzai-agents.service`, dedicated non-login account, root-owned code in `/opt/kuzai-agents`, private state in `/var/lib/kuzai-agents`, root-only administrative UNIX socket in `/run/kuzai-agents`.
- Systemd hardening, no GPU device access, loopback-only IP policy and capped CPU/RAM/task counts. Live validation includes a fixed local network canary and an unprivileged peer rejection test. The service idles until a root-only synthetic self-test is requested. No general shell, Git, file or arbitrary network tools are exposed.
- The agent deployment does not modify the shared inference engine. Existing prototype telemetry is preserved separately. The service database and root-side GOGIT publisher remain isolated; a separate future host sampler will provide continuous global GPU monitoring.


</details>

<details>
<summary><strong><code>STEP 07B MAINTENANCE</code></strong></summary>

---

#### **`STEP 07B MAINTENANCE`**

- [STEP 07A verified isolation and restart](reports/assistant-results/history/KUZAI-AGENTS-07A-RESTART-PERSISTENCE-002.json): private code and data, root-only control, non-root runtime, network canary and four persistent successful tasks passed.
- Root-side maintenance tool supports verification, consistent SQLite backup with SHA-256, isolated restore verification, explicit allowlisted code updates and a synthetic abandoned-task recovery test. Unit changes require separate review. No automatic upgrades or restoration over the live database.
- Concurrent synthetic clients are tested for serialized execution and complete per-task attribution. The recovery canary creates no LLM request; no real inference is intentionally interrupted.


</details>

<details>
<summary><strong><code>STEP 08A PUBLIC-REPORT READER</code></strong></summary>

---

#### **`STEP 08A PUBLIC-REPORT READER`**

- [STEP 07B live hardening audit](reports/assistant-results/history/KUZAI-AGENTS-07B-HARDENING-001.json): recovery, backup, isolated restore, serialized concurrent clients and 8 successful persistent tasks passed.
- The first real read-only tool receives six allowlisted numeric fields from a fixed historical GOGIT report, copied by the trusted root exporter into a root-owned immutable snapshot. The model cannot select files, paths or arbitrary commands. The separate audit-only tool profile rejects arithmetic, shell and unexpected arguments.
- This is a historical snapshot, not live GitHub CI access. Agent-side networking and privilege boundaries are unchanged.


</details>

<details>
<summary><strong><code>NATIVE TELEMETRY AND PHP MONITOR</code></strong></summary>

---

#### **`NATIVE TELEMETRY AND PHP MONITOR`**

Telemetry is a core engine requirement, not a later UI dependency. The deployed PHP monitor extends the existing KUZAI-MONITOR dashboard.

- Correlate agent, task, session, request and tool-call IDs. Record input, output and total tokens, generation and prompt-processing throughput, TTFT, latency, context usage and errors when supported by the backend.
- Distinguish global Extensa counters from per-request and per-agent measurements. Validate concurrent attribution and mark unavailable measurements explicitly.
- Collect CPU, RAM, GPU utilization, VRAM, temperature, power, slots and request activity. Provide live and historical per-agent and system views.
- Use bounded asynchronous collection, SQLite WAL, configurable retention and a read-only local supervision API. Measure monitoring overhead and dropped events.
- The PHP/JavaScript dashboard is deployed; versioned installation components reside in `monitor/` and `tools/`. Its failure must not stop agents.
- Include LLM LIVE, SYSTEM LIVE, AGENTS LIVE, TASKS LIVE, TOKEN ANALYTICS, GOGIT / CI, HISTORY and SECURITY views.
- No raw prompts or responses stored by default, no privileged credentials in PHP, and no private telemetry published to GitHub. GOGIT remains restricted to approved public audit metrics.


</details>

<details>
<summary><strong><code>ROADMAP</code></strong></summary>

---

#### **`ROADMAP`**

| Step | Milestone | Status |
| --- | --- | --- |
| 01 | FHC2 preflight | Complete |
| 02 | Independent Git repository | Complete |
| 03 | Python environment | Complete |
| 04 | GOGIT and CPU CI foundation | Complete |
| 05 | Qwen structured tool-calling tests and production profile | Complete |
| 06 | Telemetry schema and instrumented read-only agent prototype (synthetic tools) | Complete |
| 07 | Unprivileged runtime, sandbox and security validation | Complete |
| 08 | Extended CI and agent workflow integration | 08A/08B/08C accepted |
| 09A/09B | Bounded orchestration and PHP monitor | Technically accepted |
| 10 | Extended read-only agent tools | 10A/10B/10C/10D/10E accepted |
| 11 | Controlled Mini-Kuzai integration | Components qualified; STEP 12 technical runtime gates installed |
| 12 | Global qualification and monitoring load tests | START/FINAL integration PASS; full automatic closure not qualified; remaining load tests pending |
| V87 | Runtime migration and deferred orchestration | Runtime and systemd deferred worker deployed; live three-agent processing and receipt recovery qualified; START/FINAL worker binding pending |

Isolation must be validated before any real agent execution against system resources. Initial tool tests will use synthetic tools only.


</details>

<details>
<summary><strong><code>DOCUMENTATION CONVENTIONS</code></strong></summary>

---

#### **`DOCUMENTATION CONVENTIONS`**

- Use only the ASCII hyphen-minus (`-`, U+002D) for prose dashes. Do not use Unicode em or en dashes.
- Apply this rule to README files, technical documentation and future editorial publications.
- Preserve immutable historical reports and source data.
- Use THE KUZ NETWORK signature and project-specific flat-square badges in README files.
- Format all Markdown headings and subheadings using bold inline code (for example, ``## **`Section title`**``), matching the signature's grey background.


</details>

<details>
<summary><strong><code>SECURITY AND OPERATING CONSTRAINTS</code></strong></summary>

---

#### **`SECURITY AND OPERATING CONSTRAINTS`**

- Local inference first; no autonomous privileged shell execution, merge, deployment or external publication.
- Separate agent runtime from root credentials and the trusted GOGIT publisher.
- Explicit approval for write operations; no forced Git pushes.
- Timestamped, integrity-checked backups before configuration changes.
- No secrets, private conversations or raw audit output in public reports.
- No Mini-Kuzai training, BLIND access or V87 start as part of this installation.


</details>

<details>
<summary><strong><code>KNOWN LIMITATIONS</code></strong></summary>

---

#### **`KNOWN LIMITATIONS`**

Synthetic tool calling and the STEP 07 unprivileged runtime are validated. STEP 09A orchestration and STEP 09B monitor are technically accepted. Native generation rate remains nullable if the backend omits timings. TTFT is first generated fragment; first visible text is recorded independently. GPU metrics remain explicitly system-wide. GOGIT recovery after an interrupted transaction is manual; failure handling has been tested with simulated Git errors, and successful transactions with an isolated local Git remote. Not all integration and security tests are yet persistent CI tests. Report schema extensions for STEP_STATUS and NEXT_ACTION are planned. The model API is bound to loopback; new tool profiles require separate boundary qualification.


</details>

<details>
<summary><strong><code>PROJECT</code></strong></summary>

---

#### **`PROJECT`**

Part of THE KUZ NETWORK / KUZLAB. Independent, self-hosted research and development.

- [Mini-Kuzai](https://github.com/Kusanagi8200/Mini-Kuzai)
- [KUZAI.ORG](https://kuzai.org)

Open-source intent; licensing terms should be formalized in a dedicated LICENSE file before distribution.

</details>

<details>
<summary><strong><code>STEP 08C MINI-KUZAI V86 INTEGRATION</code></strong></summary>

---

#### **`STEP 08C MINI-KUZAI V86 INTEGRATION`**

- [08A public audit acceptance](reports/assistant-results/history/KUZAI-AGENTS-08A-PUBLIC-AUDIT-001.json) and [08B isolation regression](reports/assistant-results/history/KUZAI-AGENTS-08B-ISOLATION-REGRESSION-001.json) accepted; 11 successful tasks persisted.
- Dedicated KUZ-MINI runtime profile: one read-only tool restricted to 11 numerical fields from the pinned [V86 historical report](https://github.com/Kusanagi8200/Mini-Kuzai/blob/main/reports/assistant-results/history/PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-REVIEW-001.json).
- Root exports a fixed snapshot after Git blob and producer SHA-256 verification. No source repository access by the daemon, no BLIND, checkpoint, training or V87 action.
- Historical controlled scientific report only; not a current project-state or final-closure assertion. Semantic validation and peak-memory observation remain incomplete in this report.
- Live FHC2 acceptance passed: 3 GOGIT tests, 15 successful tasks persisted.


</details>

<details>
<summary><strong><code>STEP 09A BOUNDED MULTI-AGENT ORCHESTRATION</code></strong></summary>

---

#### **`STEP 09A BOUNDED MULTI-AGENT ORCHESTRATION`**

- Fixed sequence KUZ-AUDIT, KUZ-MINI and KUZ-CI, with a shared telemetry batch identifier.
- Each stage must call its approved tool exactly once and return the validated result. The first live attempt stopped at KUZ-MINI; two tools and four requests completed, but the paired text response was not accepted. The initial report does not determine the exact reason. The corrected workflow reads the actual structured tool payload, verifies it against the fixed snapshot, checks the agent's single integer response, and hands the two verified counts to KUZ-CI for a read-only total.
- Stop on failure; no arbitrary task, shell, Git write, CI dispatch, training or BLIND access. Historical data only. Business-level acceptance is recorded in GOGIT; SQLite task status remains engine-level execution status.
- [First attempt (failed acceptance)](reports/assistant-results/history/KUZAI-AGENTS-09A-ORCHESTRATION-001.json) remains immutable. Corrected audit uses a new producer and new step IDs. Numerical diagnosis: FAIL_STAGE 0/1/2/3 (none/AUDIT/MINI/CI), FAIL_KIND 0/1/2/3/4 (none/execution/format/value/tool contract). CPU tests and live FHC2 acceptance required.


</details>

<details>
<summary><strong><code>STEP 09B ACCEPTANCE</code></strong></summary>

---

#### **`STEP 09B ACCEPTANCE`**

- [Live monitor qualification](reports/assistant-results/history/KUZAI-AGENTS-09B-MONITOR-FINAL-001.json): 11/11 checks passed.
- Dedicated five-second systemd timer exports bounded read-only SQLite metadata to a private snapshot readable by Apache. Apache cannot write the snapshot directory or read the database.
- PHP/JavaScript dashboard extends the existing monitor at `/var/www/html/KUZAI-MONITOR`. Global GPU metrics are not per-agent measurements.
- The layout patch versions the FHC2 visual refinements: agent section order, compact values, batch wrapping, chart spacing, individual card inversion and dynamic model banner. First-install tooling backs up both PHP files and validates syntax before installation. Model discovery uses loopback /v1/models with an 800 ms timeout per refresh. Existing installations must not rerun the first-install script; live reconciliation and qualification are separate. V87 remains paused.


</details>

<details>
<summary><strong><code>STEP 10A TOOL INVENTORY</code></strong></summary>

---

#### **`STEP 10A TOOL INVENTORY`**

- [Tool registry and security policy](docs/STEP-10A-TOOLS.md).
- [09B final GOGIT](reports/assistant-results/history/KUZAI-AGENTS-09B-MONITOR-FINAL-002.json): 11/11 technical checks passed. [Mini-Kuzai documentation PR #51](https://github.com/Kusanagi8200/Mini-Kuzai/pull/51) merged after CPU documentation validation.
- STEP 10B uses a pinned historical monitor report projection and a dedicated KUZ-AUDIT profile. Root-only export and control command are qualified; no direct agent GitHub credentials or V87 start.


</details>

<details>
<summary><strong><code>STEP 10B ACCEPTANCE</code></strong></summary>

---

#### **`STEP 10B ACCEPTANCE`**

- [Live GOGIT qualification 004](reports/assistant-results/history/KUZAI-AGENTS-10B-GOGIT-RUNTIME-004.json): 8/8 checks passed. Fixed historical report only, not live GitHub state.
- PR #38 corrected persisted tool identity; PR #39 corrected WAL/SHM sandbox access. The exporter retains SQL read-only mode and a read-only main database mount, but its private state directory is writable for sidecars. This is a security tradeoff, not a fully read-only filesystem boundary. Apache remains isolated.
- [STEP 10C acceptance](docs/STEP-10C-PLAN.md): historical scientific reports only; V87 remains paused.


</details>

<details>
<summary><strong><code>STEP 10C ACCEPTANCE</code></strong></summary>

---

#### **`STEP 10C ACCEPTANCE`**

- [Live scientific runtime qualification](reports/assistant-results/history/KUZAI-AGENTS-10C-SCIENTIFIC-RUNTIME-001.json): 8/8 PASS on 2026-12-21, including the unchanged model PID.
- Five public V84-V86 reports, three producer hashes and verified provenance chains; an isolated KUZ-MINI scientific profile exposes `get_mini_kuzai_scientific_history` without arguments. Named tool telemetry is available in KUZAI-MONITOR. Existing tools remain profile-scoped.
- Historical projection only, not current project state or a new scientific execution; V85 technical-only closure and V86 telemetry reserve remain preserved. No raw datasets, BLIND, training, checkpoint access or V87 start.
- [STEP 10D-01 inventory and design](docs/STEP-10D-PLAN.md): four active public CPU workflows, five fixed observations, fixed registry and isolated KUZ-CI status profile. No V87 start.
- STEP 10D-02 adds a standalone anonymous HTTPS collector, strict read-only projection and SHA-256 backed atomic snapshot publication. CPU qualification is independent of the model; live FHC2 qualification is recorded below.
- STEP 10D-03 implements a dedicated KUZ-CI profile with `get_github_ci_status` only, fixed-path root-owned fresh snapshot validation, and root-only synthetic status audit. Existing service configuration is unchanged.
- STEP 10D-04 adds named-tool MONITOR telemetry and ten numeric GOGIT qualification gates, including unchanged model and agent PIDs during the audit. Guarded grouped FHC2 procedure is `tools/qualify_ci_status.sh`; live execution requires an approved main commit and separate authorization.


</details>

<details>
<summary><strong><code>STEP 10D ACCEPTANCE</code></strong></summary>

---

#### **`STEP 10D ACCEPTANCE`**

- [Live CI status runtime qualification](reports/assistant-results/history/KUZAI-AGENTS-10D-CI-RUNTIME-001.json): 10/10 PASS on 2026-12-21. Fresh anonymous public observations from both repositories, bounded KUZ-CI tool answer, exact matching MONITOR batch and isolation, unchanged agent/model PIDs during qualification.
- Status is a bounded observation, not current HEAD, a general CI success assertion or authorization to execute workflows. UNKNOWN is never PASS. No periodic refresh timer or agent credentials; snapshot expires after 300 seconds.
- [STEP 10E plan](docs/STEP-10E-PLAN.md): cross-profile qualification and monitor telemetry, accepted. V87 remains paused.


</details>

<details>
<summary><strong><code>STEP 10E ACCEPTANCE AND STEP 10 CLOSURE</code></strong></summary>

---

#### **`STEP 10E ACCEPTANCE AND STEP 10 CLOSURE`**

- [Live FHC2 qualification](reports/assistant-results/history/KUZAI-AGENTS-10E-CROSS-PROFILE-RUNTIME-001.json): 18/18 PASS on 2026-12-21; CPU CI #191 passed after publication.
- Verified backup files, isolated SQLite restore, runtime code hashes, profile denial, exact request/tool/task counts, MONITOR batch and HTTP, isolation and unchanged model PID during qualification.
- STEP 10 technically accepted. STEP 11 component qualification is recorded below; V87 remains paused. No training or BLIND access authorized.





</details>

<details>
<summary><strong><code>STEP 11 - QUALIFIED DEV-FLOW COMPONENTS (2026-12-21)</code></strong></summary>

---

#### **`STEP 11 - QUALIFIED DEV-FLOW COMPONENTS (2026-12-21)`**

The three dedicated read-only routes were qualified against real SQLite and MONITOR batches in `KUZAI-AGENTS-11-07-FLOW-RUNTIME-001` (six metrics PASS). The pinned V86 historical receipt audit `KUZAI-AGENTS-11-09-RECEIPTS-001` reports `HISTORICAL_RECEIPTS_PASS=1`. The MONITOR renderer distinguishes retained route observations from release authorization. The deployment procedure reached GOGIT after its HTTP checks; the receipt report does not independently attest graphical deployment.

STEP 11 qualified START and FINAL predicates as components; STEP 12 subsequently installed authorization gates. Historical receipt consistency does not independently verify live posts, LinkedIn headers or duplicate absence. Historical receipt status is not yet rendered in MONITOR. No V87, training, BLIND access or republication is authorized by these qualifications. Remaining live publication qualification requires trusted phase-specific evidence and explicit authorization.


</details>

<details>
<summary><strong><code>STEP 12 - RUNTIME INTEGRATION / PARTIAL QUALIFICATION</code></strong></summary>

---

#### **`STEP 12 - RUNTIME INTEGRATION / PARTIAL QUALIFICATION`**

STEP 10E passed 18/18 checks ([GOGIT](https://github.com/Kusanagi8200/KUZAI-AGENTS/blob/main/reports/assistant-results/history/KUZAI-AGENTS-10E-CROSS-PROFILE-RUNTIME-001.json)); STEP 11 components and STEP 12 START/FINAL technical runtime gates are qualified ([STEP 12-03E](https://github.com/Kusanagi8200/KUZAI-AGENTS/blob/main/reports/assistant-results/history/KUZAI-AGENTS-12-03E-INTEGRATION-001.json)). INTEGRATION_PASS=1; LINKEDIN_LIVE_HEADER_VERIFIED=0; FULL_AUTOMATIC_CLOSURE=0. No new authorized START/FINAL publication was exercised.

See [qualification record](docs/STEP-12-03-QUALIFICATION.md). [KUZAI-TRAIN](https://github.com/Kusanagi8200/KUZAI-TRAIN) provides the technical training support layer for MINI-KUZAI. [Network procedure](MAJ-THEKUZNETWORK.md).


</details>

<details>
<summary><strong><code>KUZAI-TRAIN STEP 05B - READ-ONLY AGENT BINDING</code></strong></summary>

---

#### **`KUZAI-TRAIN STEP 05B - READ-ONLY AGENT BINDING`**

[Historical KUZAI-TRAIN binding](docs/STEP-05B-KUZAI-TRAIN-BINDING.md) adds an isolated KUZ-MINI profile and read-only bounded projection with provenance. The monitor recognizes the consultation event, not live training state. Initial CPU qualification was followed by controlled FHC2 deployment and STEP 05J runtime acceptance. No V87 authorization.


</details>

<details>
<summary><strong><code>KUZAI-TRAIN STEP 05J - RUNTIME ACCEPTANCE</code></strong></summary>

---

#### **`KUZAI-TRAIN STEP 05J - RUNTIME ACCEPTANCE`**

The restricted historical consultation route is deployed on FHC2.

- 190 local CPU tests and remote CI passed.
- Three controlled runtime consultations passed.
- Monitor matched three batches, six requests and three tool events.
- SQLite integrity, PHP and HTTP checks passed.
- Model server PID remained unchanged during deployment.
- Initial automatic tool-selection and answer failures remain documented.

[Integration qualification](https://github.com/Kusanagi8200/KUZAI-TRAIN/blob/main/reports/assistant-results/history/KUZAI-TRAIN-05J-INTEGRATION-QUALIFICATION-001.txt).

STEP 05K read-only training telemetry installation is closed with reservations (2026-12-23). Exporter, tool transport and monitor integration are qualified; exact LLM answer conformity and live training graphs remain unqualified. Explicit binding to the next authorized run is required. See [KUZAI-TRAIN](https://github.com/Kusanagi8200/KUZAI-TRAIN#readme). No training, BLIND access or V87 start is authorized.


</details>

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2027`**
