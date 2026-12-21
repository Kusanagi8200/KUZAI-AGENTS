"""Acquire technical START evidence without authorizing or publishing."""
from tools.export_ci_status import fetch
from tools.dev_flow_ci_proof import exact_mini_proof
from core.flow_ci_evidence import exact_ci
from core.flow_contract import evaluate

def collect_start_evidence(mini_sha, agents_sha, ci_source, observe, clock, acquire=fetch, *, phase="START-DEV-FLOW"):
    """Trusted caller supplies pinned commits and bounded observation collector.
    Reacquire CI after observation; never infer operator authorization.
    """
    try:
        before = ci_source()
        if not exact_ci(before, int(clock()), {"AGENTS_CPU_MAIN": agents_sha}):
            return None
        first = exact_mini_proof(acquire("Mini-Kuzai", mini_sha=mini_sha), mini_sha, int(clock()))
        if first is None:
            return None
        observations = observe()
        if not evaluate(phase, observations):
            return None
        after = ci_source()
        if after != before or not exact_ci(after, int(clock()), {"AGENTS_CPU_MAIN": agents_sha}):
            return None
        last = exact_mini_proof(acquire("Mini-Kuzai", mini_sha=mini_sha), mini_sha, int(clock()))
        if last != first:
            return None
        return {"mini_sha": mini_sha, "agents_sha": agents_sha,
                "mini_ci": last, "observations": observations}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, OverflowError):
        return None
