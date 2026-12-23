"""KUZAI-AGENTS GOGIT public audit interface."""

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core.public_metrics import validate_step
from core.public_report import build_report, serialize_report
from core.git_transaction import git, require_synchronized

AUDITS = {
    "tools/public-audits/kuzai_train_deploy_preflight.py": {**{k: 1 for k in ("TRAIN_REPO_PASS", "SOURCE_BASELINE_PASS", "SERVICES_ACTIVE", "BACKUP_ROOTS_PASS", "SAFE_TARGETS_PASS", "AGENT_ENGINE_BASELINE_PASS", "AGENT_TELEMETRY_BASELINE_PASS", "AGENT_OTHER_CODE_BASELINE_PASS", "MONITOR_EXPORTER_BASELINE_PASS", "MONITOR_PHP_BASELINE_PASS", "MONITOR_RENDERER_BASELINE_PASS", "PHP_LINT_PASS", "DB_IDLE_PASS", "PROJECTION_PASS", "SNAPSHOT_TARGET_PASS", "MODEL_AGENT_PID_UNCHANGED", "PREFLIGHT_PASS")}, **{k: 0 for k in ("TRAINING_STARTED", "V87_STARTED", "SERVICE_RESTARTED", "PRODUCTION_DEPLOYED")}},
    "tools/public-audits/step12_final_integration.py": {**{k:1 for k in ("GATES_INSTALLED","UNAUTHORIZED_START_DENIED","UNAUTHORIZED_FINAL_DENIED","PENDING_REQUESTS_ZERO","MEDIA_PENDING_ZERO","SERVICES_ACTIVE","START_RUNTIME_PASS","FINAL_RUNTIME_PASS","V86_PROVENANCE_PASS","GITHUB_LIVE_RECONCILIATION","YOUTUBE_LIVE_PUBLIC","LINKEDIN_JOURNAL_PASS","INTEGRATION_PASS")}, "LINKEDIN_LIVE_HEADER_VERIFIED":0, "FULL_AUTOMATIC_CLOSURE":0},
    "tools/public-audits/step11_receipts.py": {"HISTORICAL_RECEIPTS_PASS": 1},
    "tools/public-audits/step12_start_runtime.py": {"START_RUNTIME_PASS": 1},
    "tools/public-audits/step11_flow_runtime.py": {k: 1 for k in ("COLLECTION_PASS","MODEL_UNCHANGED","AGENT_UNCHANGED","ISOLATION_PASS","MONITOR_ISOLATION_PASS","QUALIFICATION_PASS")},
    "tools/public-audits/step11_inventory.py": {**{f"{p}_{k}": 100000 for p in ("AGENTS", "MINI") for k in ("WORKFLOWS", "GOGIT", "DEV_FLOW", "MONITOR")}, "INVENTORY_PASS": 1},
    "tools/public-audits/cross_profile_runtime.py": {k: 1 for k in ("BACKUP_FILES_PASS","ISOLATED_RESTORE_PASS","INVENTORY_PASS","CODE_HASH_PASS","SNAPSHOTS_PASS","PROFILE_DENIAL_PASS","TOOL_ANSWERS_PASS","TASK_COUNT_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_BATCH_PASS","MONITOR_HTTP_PASS","MONITOR_ISOLATION_PASS","ISOLATION_PASS","MODEL_UNCHANGED","AGENT_UNCHANGED","DB_INTEGRITY_PASS","QUALIFICATION_PASS")},
    "tools/public-audits/ci_status_runtime.py": {k: 1 for k in ("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS","MODEL_UNCHANGED","AGENT_UNCHANGED","ISOLATION_PASS","MONITOR_ISOLATION_PASS","QUALIFICATION_PASS")},
    "tools/public-audits/scientific_runtime.py": {k: 1 for k in ("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS","MODEL_UNCHANGED","ISOLATION_PASS","QUALIFICATION_PASS")},
    "tools/public-audits/gogit_runtime.py": {k: 1 for k in ("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS","MODEL_UNCHANGED","ISOLATION_PASS","QUALIFICATION_PASS")},
    "tools/public-audits/monitor_final.py": {"TIMER_ACTIVE": 1, "TIMER_ENABLED": 1, "APACHE_READ_PASS": 1, "APACHE_WRITE_DENIED": 1, "DB_PRIVATE_PASS": 1, "SNAPSHOT_FRESH": 1, "SCHEMA_PASS": 1, "PHP_PASS": 1, "MODEL_ACTIVE": 1, "AGENTS_ACTIVE": 1, "MONITOR_PASS": 1},
    "tools/public-audits/monitor_inventory.py": {
        "MONITOR_PRESENT": 1, "BACKUP_DIR_PRESENT": 1,
        "PHP_FILES": 100000, "JS_FILES": 100000, "CSS_FILES": 100000, "JSON_FILES": 100000,
        "APACHE_ACTIVE": 1, "AGENTS_ACTIVE": 1, "MODEL_ACTIVE": 1,
        "AGENT_TELEMETRY_PRESENT": 1, "SYSTEM_TELEMETRY_PRESENT": 1,
        "CODE_HASH_PASS": 1, "DB_INTEGRITY_PASS": 1, "INVENTORY_PASS": 1,
    },
    "tools/public-audits/agent_orchestration_v2.py": {
        "CODE_HASH_PASS": 1, "AUDIT_PASS": 1, "MINI_PASS": 1, "CI_PASS": 1, "HANDOFF_PASS": 1,
        "TASKS": 3, "AGENTS": 3, "REQUESTS": 12, "TOOLS": 9, "USAGE_RECORDS": 12, "TTFT_RECORDS": 12,
        "ORDER_PASS": 1, "TOOL_PROFILE_PASS": 1, "MODEL_UNCHANGED": 1, "DB_INTEGRITY_PASS": 1, "FAIL_STAGE": 3, "FAIL_KIND": 4,
    },

    "tools/public-audits/agent_orchestration.py": {
        "CODE_HASH_PASS": 1, "AUDIT_PASS": 1, "MINI_PASS": 1, "CI_PASS": 1, "HANDOFF_PASS": 1,
        "TASKS": 3, "AGENTS": 3, "REQUESTS": 12, "TOOLS": 9, "USAGE_RECORDS": 12, "TTFT_RECORDS": 12,
        "ORDER_PASS": 1, "TOOL_PROFILE_PASS": 1, "MODEL_UNCHANGED": 1, "DB_INTEGRITY_PASS": 1,
    },
    "tools/public-audits/agent_mini_kuzai_readonly.py": {
        "SNAPSHOT_PASS": 1, "CODE_HASH_PASS": 1, "PROFILE_DENIAL_PASS": 1,
        "ARGUMENT_REJECTION_PASS": 1, "UNKNOWN_TOOL_REJECTION_PASS": 1,
        "ANSWER_PASS": 1, "REQUESTS": 4, "READ_TOOL_CALLS": 3, "TOTAL_TOOL_CALLS": 3,
        "TTFT_RECORDS": 4, "USAGE_RECORDS": 4, "MODEL_UNCHANGED": 1, "AGENT_ID_PASS": 1,
    },

    "tools/public-audits/agent_project_readonly.py": {
        "SNAPSHOT_PASS": 1, "CODE_HASH_PASS": 1, "PROFILE_DENIAL_PASS": 1,
        "ARGUMENT_REJECTION_PASS": 1, "UNKNOWN_TOOL_REJECTION_PASS": 1,
        "ANSWER_PASS": 1, "REQUESTS": 4, "READ_TOOL_CALLS": 3, "TOTAL_TOOL_CALLS": 3,
        "TTFT_RECORDS": 4, "USAGE_RECORDS": 4, "MODEL_UNCHANGED": 1,
    },
    "tools/public-audits/agent_runtime_hardening.py": {
        "SERVICE_ACTIVE": 1, "SERVICE_ENABLED": 1, "MODEL_UNCHANGED": 1,
        "CODE_HASH_PASS": 1, "RECOVERY_PASS": 1, "RECOVERY_NO_INFERENCE": 1,
        "BACKUP_HASH_PASS": 1, "RESTORE_PASS": 1, "CONCURRENT_CLIENTS": 2,
        "BATCHES_PASS": 1, "SERIALIZATION_PASS": 1, "TASKS": 4,
        "REQUESTS": 16, "TOOLS": 12, "USAGE_RECORDS": 16, "TTFT_RECORDS": 16,
        "PERSISTED_SUCCESS_TASKS": 1000000, "LIVE_DB_INTEGRITY": 1,
    },
    "tools/public-audits/agent_runtime_isolation.py": {
        "SERVICE_ACTIVE": 1, "SERVICE_ENABLED": 1, "ACCOUNT_PASS": 1, "MAINPID_PASS": 1,
        "NONROOT_PASS": 1, "NO_NEW_PRIVS_PASS": 1, "CAPABILITIES_EMPTY_PASS": 1,
        "ROOT_HIDDEN_PASS": 1, "CODE_READONLY_PASS": 1, "ETC_READONLY_PASS": 1,
        "CREDENTIAL_ENV_ABSENT": 1, "STATE_PRIVATE_PASS": 1, "SOCKET_PRIVATE_PASS": 1,
        "UNKNOWN_COMMAND_REJECTED": 1, "UNPRIVILEGED_PEER_REJECTED": 1,
        "LOOPBACK_CANARY_CONTROL_PASS": 1, "NETWORK_RESTRICTION_PASS": 1,
        "CANARY_BIND_PASS": 1, "CANARY_BIND_ERRNO": 4096, "CANARY_CONTROL_ERRNO": 4096, "SELFTEST_STARTED": 1,
        "RESOURCE_LIMITS_PASS": 1, "MODEL_SERVICE_ACTIVE": 1,
        "DEPLOYED_CODE_HASH_PASS": 1, "UNIT_HASH_PASS": 1, "ANSWERS_PASS": 1,
        "TASKS": 2, "REQUESTS": 8, "TOOLS": 6, "USAGE_RECORDS": 8, "TTFT_RECORDS": 8,
        "DB_PERSISTENCE_PASS": 1, "DB_PRIVATE_PASS": 1, "DB_OWNER_PASS": 1,
        "PERSISTED_TASKS": 1000000,
    },
    "tools/public-audits/agent_runtime_telemetry.py": {
        "AUDIT_AGENT_PASS": 1, "CI_AGENT_PASS": 1, "TASKS": 2, "SUCCESS_TASKS": 2,
        "AGENTS": 2, "REQUESTS": 8, "STREAM_REQUESTS": 8, "TOOL_EVENTS": 6,
        "ACCEPTED_TOOLS": 6, "USAGE_RECORDS": 8, "PROMPT_TOKENS": 262144,
        "COMPLETION_TOKENS": 4096, "TOTAL_TOKENS": 262144, "TTFT_AVAILABLE": 8,
        "TTFT_MIN_MS": 60000, "TTFT_MAX_MS": 60000, "VISIBLE_AVAILABLE": 8,
        "GENERATION_RATE_AVAILABLE": 8, "EFFECTIVE_RATE_AVAILABLE": 8,
        "REQUEST_ELAPSED_MS": 420000, "CLIENT_CPU_MS": 420000,
        "SYSTEM_SAMPLES": 1000, "CPU_SAMPLES": 1000, "RAM_SAMPLES": 1000,
        "GPU_SAMPLES": 1000, "GPU_TEMP_SAMPLES": 1000, "GPU_POWER_SAMPLES": 1000,
        "GPU_FREE_MIN_MIB": 1000000, "SAMPLER_ERRORS": 2000, "SAMPLER_STOP_PASS": 1,
        "WAL_PASS": 1, "PRIVATE_MODE_PASS": 1, "ATTRIBUTION_PASS": 1,
        "PERSISTENCE_PASS": 1, "GLOBAL_SCOPE_PASS": 1, "NO_RAW_CONTENT_PASS": 1,
    },
    "tools/public-audits/agent_engine_live.py": {
        "AUDIT_AGENT_PASS": 1, "CI_AGENT_PASS": 1, "TASKS": 2, "SUCCESS_TASKS": 2,
        "AGENTS": 2, "REQUESTS": 8, "TOOL_EVENTS": 6, "ACCEPTED_TOOLS": 6,
        "USAGE_RECORDS": 8, "PROMPT_TOKENS": 262144, "COMPLETION_TOKENS": 4096,
        "TOTAL_TOKENS": 262144, "REQUEST_ELAPSED_MS": 180000, "CLIENT_CPU_MS": 180000,
        "WAL_PASS": 1, "PRIVATE_MODE_PASS": 1, "ATTRIBUTION_PASS": 1,
        "NO_RAW_CONTENT_PASS": 1, "TTFT_NULL_PASS": 1, "UNKNOWN_REJECTED": 1,
        "INVALID_ARGS_REJECTED": 1,
    },
    "tools/public-audits/qwen35_native_capacity.py": {
        "API_PASS": 1, "MODEL_PASS": 1, "CONTEXT_PASS": 1, "TOKENIZE_PASS": 1,
        "TOKENIZED_PROMPT": 65536, "OUTPUT_REQUESTED": 8192, "PROMPT_TOKENS": 65536,
        "COMPLETION_TOKENS": 65536, "LIMIT_STOP": 1, "CONTEXT_NOT_TRUNCATED": 1,
        "PROMPT_COUNT_PASS": 1, "CAPACITY_PASS": 1, "ELAPSED_MS": 1500000,
        "OUTPUT_TOKENS_SEC_X100": 10000000, "GPU_SAMPLES": 2000,
        "GPU_FREE_MIN_MIB": 1000000, "GPU_MARGIN_PASS": 1, "HEALTH_AFTER_PASS": 1,
    },
    "tools/public-audits/qwen35_production.py": {
        "SERVICE_ACTIVE": 1, "SERVICE_ENABLED": 1, "PROFILE_PASS": 1,
        "MODEL_PASS": 1, "CONTEXT_PASS": 1, "TOKENIZE_PASS": 1, "RETRIEVAL_PASS": 1,
        "RETRIEVAL_PROMPT_TOKENS": 65536, "RETRIEVAL_FINISH_STOP": 1,
        "OUTPUT_REQUESTED": 8192, "OUTPUT_API_PASS": 1, "OUTPUT_TOKENS": 65536,
        "OUTPUT_VISIBLE_PASS": 1, "OUTPUT_FINISH_LENGTH": 1, "OUTPUT_LIMIT_PASS": 1,
        "OUTPUT_PROMPT_TOKENS": 65536, "OUTPUT_MS": 900000, "OUTPUT_TOKENS_SEC_X100": 10000000,
        "GPU_SAMPLES": 2000, "GPU_FREE_MIN_MIB": 1000000, "GPU_MARGIN_PASS": 1,
        "HEALTH_AFTER_PASS": 1, "METRICS_ENDPOINT_PASS": 1,
    },
    "tools/public-audits/qwen35_budget_128_on.py": {"BUDGET_REQUESTED":2048,"BUDGET_OBSERVED":1,"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":8192,"VISIBLE_TOKENS":8192,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":4096,"FINISH_STOP":1,"ELAPSED_MS":450000},
    "tools/public-audits/qwen35_budget_512_on.py": {"BUDGET_REQUESTED":2048,"BUDGET_OBSERVED":1,"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":8192,"VISIBLE_TOKENS":8192,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":4096,"FINISH_STOP":1,"ELAPSED_MS":450000},
    "tools/public-audits/qwen35_budget_1024_on.py": {"BUDGET_REQUESTED":2048,"BUDGET_OBSERVED":1,"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":8192,"VISIBLE_TOKENS":8192,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":4096,"FINISH_STOP":1,"ELAPSED_MS":450000},
    "tools/public-audits/qwen35_budget_2048_on.py": {"BUDGET_REQUESTED":2048,"BUDGET_OBSERVED":1,"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":8192,"VISIBLE_TOKENS":8192,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":4096,"FINISH_STOP":1,"ELAPSED_MS":450000},
    "tools/public-audits/qwen35_budget_options.py": {"PROCESS_UNIQUE":1,"HELP_PASS":1,"REASONING_BUDGET_OPTION":1,"REASONING_BUDGET_MESSAGE_OPTION":1,"REASONING_FORMAT_OPTION":1,"REASONING_OPTION":1},
    "tools/public-audits/qwen35_thinking_4096_on.py": {"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":16384,"VISIBLE_TOKENS":16384,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":8192,"FINISH_STOP":1,"ELAPSED_MS":450000},
    "tools/public-audits/qwen35_thinking_8192_on.py": {"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":16384,"VISIBLE_TOKENS":16384,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":8192,"FINISH_STOP":1,"ELAPSED_MS":450000},
    "tools/public-audits/qwen35_thinking_off.py": {"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":4096,"VISIBLE_TOKENS":4096,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":2048,"FINISH_STOP":1,"ELAPSED_MS":180000},
    "tools/public-audits/qwen35_thinking_on.py": {"API_PASS":1,"THINKING_ENABLED":1,"ANSWER_PASS":1,"REASONING_PRESENT":1,"REASONING_TOKENS_AVAILABLE":1,"REASONING_TOKENS":4096,"VISIBLE_TOKENS":4096,"VISIBLE_TOKENS_AVAILABLE":1,"PROMPT_TOKENS":65536,"COMPLETION_TOKENS":2048,"FINISH_STOP":1,"ELAPSED_MS":180000},
    "tools/public-audits/qwen35_thinking_tools.py": {"API_PASS":1,"TOOL_CALL_PASS":1,"ARGUMENTS_PASS":1,"TOOL_RESULT_PASS":1,"REPEAT_PASS":1,"UNKNOWN_TOOL_REJECTED":1,"PROMPT_TOKENS":400000,"COMPLETION_TOKENS":400000,"USAGE_AVAILABLE":4,"ELAPSED_MS":400000},
    "tools/public-audits/qwen35_runtime.py": {"PROCESS_UNIQUE":1,"LOOPBACK_PASS":1,"CONTEXT_ARG_PASS":1,"KV_K_ARG_PASS":1,"KV_V_ARG_PASS":1,"FLASH_ARG_PASS":1,"GPU_LAYERS_ARG_PASS":1,"PARALLEL_ARG_PASS":1,"JINJA_ARG_PASS":1,"MODEL_READABLE":1,"BINARY_EXECUTABLE":1,"OLD_SERVICE_INACTIVE":1,"OLD_SERVICE_ENABLED":1,"PROPS_CONTEXT_AVAILABLE":1,"PROPS_CONTEXT_PASS":1,"GPU_PROCESS_PRESENT":1},
    "tools/public-audits/qwen35_context_8192.py": {
        "TARGET_TOKENS": 8192, "TOKENIZE_PASS": 1, "API_PASS": 1, "CONTEXT_PASS": 1,
        "START_PASS": 1, "MIDDLE_PASS": 1, "END_PASS": 1, "RETRIEVAL_PASS": 1,
        "PROMPT_TOKENS": 65536, "COMPLETION_TOKENS": 128, "ELAPSED_MS": 900000,
        "GPU_FREE_MIN_MIB": 1000000, "GPU_SAMPLES": 1000, "FINISH_STOP": 1,
    },
    "tools/public-audits/qwen35_context_16384.py": {
        "TARGET_TOKENS": 16384, "TOKENIZE_PASS": 1, "API_PASS": 1, "CONTEXT_PASS": 1,
        "START_PASS": 1, "MIDDLE_PASS": 1, "END_PASS": 1, "RETRIEVAL_PASS": 1,
        "PROMPT_TOKENS": 65536, "COMPLETION_TOKENS": 128, "ELAPSED_MS": 900000,
        "GPU_FREE_MIN_MIB": 1000000, "GPU_SAMPLES": 1000, "FINISH_STOP": 1,
    },
    "tools/public-audits/qwen35_context_32768.py": {
        "TARGET_TOKENS": 32768, "TOKENIZE_PASS": 1, "API_PASS": 1, "CONTEXT_PASS": 1,
        "START_PASS": 1, "MIDDLE_PASS": 1, "END_PASS": 1, "RETRIEVAL_PASS": 1,
        "PROMPT_TOKENS": 65536, "COMPLETION_TOKENS": 128, "ELAPSED_MS": 900000,
        "GPU_FREE_MIN_MIB": 1000000, "GPU_SAMPLES": 1000, "FINISH_STOP": 1,
    },
    "tools/public-audits/qwen35_context_61440.py": {
        "TARGET_TOKENS": 61440, "TOKENIZE_PASS": 1, "API_PASS": 1, "CONTEXT_PASS": 1,
        "START_PASS": 1, "MIDDLE_PASS": 1, "END_PASS": 1, "RETRIEVAL_PASS": 1,
        "PROMPT_TOKENS": 65536, "COMPLETION_TOKENS": 128, "ELAPSED_MS": 900000,
        "GPU_FREE_MIN_MIB": 1000000, "GPU_SAMPLES": 1000, "FINISH_STOP": 1,
    },
    "tools/public-audits/qwen35_streaming.py": {
        "API_PASS": 1, "SSE_DONE": 1, "FIRST_FRAGMENT_AVAILABLE": 1,
        "FIRST_VISIBLE_AVAILABLE": 1, "FIRST_FRAGMENT_MS": 60000,
        "FIRST_VISIBLE_MS": 60000, "TOTAL_MS": 60000, "USAGE_AVAILABLE": 1,
        "PROMPT_TOKENS": 100000, "COMPLETION_TOKENS": 100000,
        "OUTPUT_TOKENS_PER_SEC_X100": 10000000,
    },
    "tools/public-audits/qwen35_multi_tools.py": {
        "CHAIN_PASS": 1, "FIRST_TOOL_PASS": 1, "SECOND_TOOL_PASS": 1,
        "FINAL_RESULT_PASS": 1, "INVALID_ARGS_REJECTED": 1, "UNKNOWN_TOOL_REJECTED": 1,
        "REQUEST_COUNT": 3, "PROMPT_TOKENS": 300000, "COMPLETION_TOKENS": 300000,
        "USAGE_AVAILABLE": 3, "LATENCY_1_MS": 60000, "LATENCY_2_MS": 60000, "LATENCY_3_MS": 60000,
    },
    "tools/public-audits/qwen35_tool_calling.py": {
        "API_PASS": 1, "TOOL_CALL_PASS": 1, "ARGUMENTS_PASS": 1,
        "TOOL_RESULT_PASS": 1, "REPEAT_PASS": 1, "UNKNOWN_TOOL_REJECTED": 1,
        "PROMPT_TOKENS": 400000, "COMPLETION_TOKENS": 400000,
        "USAGE_AVAILABLE": 4, "ELAPSED_MS": 60000,
    },
    "tools/public-audits/qwen35_benchmark.py": {
        "API_PASS": 1, "MODEL_PASS": 1, "GENERATION_PASS": 1, "USAGE_AVAILABLE": 1,
        "PROMPT_TOKENS": 100000, "COMPLETION_TOKENS": 512, "ELAPSED_MS": 60000,
        "OUTPUT_TOKENS_PER_SEC_X100": 10000000, "GPU_TOTAL_MIB": 1000000,
        "GPU_USED_MIB": 1000000, "GPU_FREE_MIB": 1000000, "FINISH_LENGTH": 1,
    },
    "tools/public-audits/model_integrity.py": {"MODEL_SIZE_PASS": 1, "MODEL_SHA256_PASS": 1},
    "tools/public-audits/engine_version.py": {
        "BUILD_NUMBER": 999999, "COMMIT_AVAILABLE": 1, "COMMIT_HEX_HIGH": 65535,
        "COMMIT_HEX_LOW": 65535, "VERSION_PASS": 1, "HELP_PASS": 1,
        "FLASH_OPTION": 1, "KV_K_OPTION": 1, "KV_V_OPTION": 1,
        "JINJA_OPTION": 1, "EMBEDDINGS_OPTION": 1, "CUDA_DEVICE_OPTION": 1,
    },
    "tools/public-audits/migration_preflight.py": {
        "HOST_PASS": 1, "SERVICE_ACTIVE": 1, "PID_FOUND": 1, "BINARY_FOUND": 1,
        "BUILD_NUMBER": 999999, "CONTEXT_CONFIGURED": 1000000, "GPU_LAYERS_CONFIGURED": 1000000,
        "PARALLEL_CONFIGURED": 1024, "FLASH_FLAG_PRESENT": 1, "KV_K_QUANTIZED": 1,
        "KV_V_QUANTIZED": 1, "EMBEDDINGS_ENABLED": 1, "GPU_TOTAL_MIB": 1000000,
        "GPU_USED_MIB": 1000000, "GPU_FREE_MIB": 1000000, "DISK_FREE_GIB": 1000000,
        "API_PASS": 1, "MODEL_CONTEXT": 1000000, "RAG_ACTIVE": 1, "CHAT_CONFIG_FOUND": 1,
        "CHAT_OLD_MODEL_REFERENCE": 1, "CUDA_BACKEND_FOUND": 1, "JINJA_FLAG_PRESENT": 1,
    },
    "tools/public-audits/qwen_streaming.py": {
        "API_PASS": 1, "SSE_DONE": 1, "FIRST_FRAGMENT_AVAILABLE": 1,
        "FIRST_VISIBLE_AVAILABLE": 1, "FIRST_FRAGMENT_MS": 60000,
        "FIRST_VISIBLE_MS": 60000, "TOTAL_MS": 60000, "USAGE_AVAILABLE": 1,
        "PROMPT_TOKENS": 100000, "COMPLETION_TOKENS": 100000,
        "OUTPUT_TOKENS_PER_SEC_X100": 10000000,
    },
    "tools/public-audits/qwen_multi_tools.py": {
        "CHAIN_PASS": 1, "FIRST_TOOL_PASS": 1, "SECOND_TOOL_PASS": 1,
        "FINAL_RESULT_PASS": 1, "INVALID_ARGS_REJECTED": 1, "UNKNOWN_TOOL_REJECTED": 1,
        "REQUEST_COUNT": 3, "PROMPT_TOKENS": 300000, "COMPLETION_TOKENS": 300000,
        "USAGE_AVAILABLE": 3, "LATENCY_1_MS": 60000, "LATENCY_2_MS": 60000, "LATENCY_3_MS": 60000,
    },
    "tools/public-audits/qwen_tool_calling.py": {
        "API_PASS": 1, "TOOL_CALL_PASS": 1, "ARGUMENTS_PASS": 1,
        "TOOL_RESULT_PASS": 1, "REPEAT_PASS": 1, "UNKNOWN_TOOL_REJECTED": 1,
        "PROMPT_TOKENS": 400000, "COMPLETION_TOKENS": 400000,
        "USAGE_AVAILABLE": 4, "ELAPSED_MS": 60000,
    },
    "tools/public-audits/documentation.py": {
        "DOC_DASH_PASS": 1,
        "DOC_HEADINGS_PASS": 1,
        "DOC_SIGNATURE_PASS": 1,
        "DOC_BADGES_PASS": 1,
        "WORKTREE_CLEAN": 1,
    },
    "tools/public-audits/gogit_selftest.py": {
        "SELFTEST_PASS": 1,
        "SELFTEST_FAIL": 0,
    },
}


def prepare_report(step, audit):
    validate_step(step)
    require_synchronized()

    if audit not in AUDITS:
        raise RuntimeError("Audit not authorized")

    path = REPO / audit

    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise RuntimeError("Invalid audit path")

    git("ls-files", "--error-unmatch", "--", audit)

    producer = path.read_bytes()

    result = subprocess.run(
        [sys.executable, "-B", str(path)],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120 if audit == "tools/public-audits/kuzai_train_deploy_preflight.py" else 1600 if audit == "tools/public-audits/step12_final_integration.py" else 600 if audit == "tools/public-audits/step11_flow_runtime.py" else 1000 if audit == "tools/public-audits/cross_profile_runtime.py" else 300 if audit == "tools/public-audits/ci_status_runtime.py" else 480 if audit == "tools/public-audits/scientific_runtime.py" else 180 if audit == "tools/public-audits/gogit_runtime.py" else 180 if audit in {"tools/public-audits/agent_orchestration.py","tools/public-audits/agent_orchestration_v2.py"} else 120 if audit in {"tools/public-audits/agent_project_readonly.py", "tools/public-audits/agent_mini_kuzai_readonly.py"} else 300 if audit == "tools/public-audits/agent_runtime_hardening.py" else 180 if audit == "tools/public-audits/agent_runtime_isolation.py" else 420 if audit == "tools/public-audits/agent_runtime_telemetry.py" else 180 if audit == "tools/public-audits/agent_engine_live.py" else 1500 if audit in {"tools/public-audits/qwen35_production.py", "tools/public-audits/qwen35_native_capacity.py"} else 600 if audit in {"tools/public-audits/qwen35_budget_128_on.py", "tools/public-audits/qwen35_budget_512_on.py", "tools/public-audits/qwen35_budget_1024_on.py", "tools/public-audits/qwen35_budget_2048_on.py"} else 600 if audit in {"tools/public-audits/qwen35_thinking_4096_on.py", "tools/public-audits/qwen35_thinking_8192_on.py"} else 450 if audit in {"tools/public-audits/qwen35_thinking_off.py", "tools/public-audits/qwen35_thinking_on.py", "tools/public-audits/qwen35_thinking_tools.py"} else 900 if audit in {"tools/public-audits/qwen35_context_8192.py", "tools/public-audits/qwen35_context_16384.py", "tools/public-audits/qwen35_context_32768.py", "tools/public-audits/qwen35_context_61440.py"} else 60,
        check=False,
    )

    if result.returncode:
        raise RuntimeError("Audit execution failed")

    require_synchronized()

    if path.read_bytes() != producer:
        raise RuntimeError("Audit changed during execution")

    return build_report(step, result.stdout, AUDITS[audit], producer)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", required=True)
    parser.add_argument("--audit", required=True)
    parser.add_argument("--dry-run", required=True, action="store_true")
    args = parser.parse_args()

    report = prepare_report(args.step, args.audit)
    print(serialize_report(report), end="")


if __name__ == "__main__":
    main()
