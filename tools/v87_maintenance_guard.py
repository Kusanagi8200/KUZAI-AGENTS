"""Prevent historical maintenance from modifying a V87 runtime."""

from pathlib import Path


V87_RUNTIME_MARKERS = (
    "core/v87_result.py",
    "tools/export_v87_result.py",
    "v87-result.json",
)


def require_legacy_runtime(runtime):
    """Fail closed when any V87 component is present."""
    runtime = Path(runtime)

    for name in V87_RUNTIME_MARKERS:
        path = runtime / name

        if path.exists() or path.is_symlink():
            raise RuntimeError(
                "V87_RUNTIME_REQUIRES_DEDICATED_MAINTENANCE"
            )
