"""Read-only tracked interface inventory; no inference or workflow execution."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MINI = Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
MINI_COMMIT = "96e90f6110c844afd2ba2e52d57bb2a99d1230f0"

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   text=True, timeout=10).strip()

def classify(paths):
    return {
        "WORKFLOWS": sum(p.startswith(".github/workflows/") for p in paths),
        "GOGIT": sum(p.startswith("tools/") and "gogit" in p.lower() for p in paths),
        "DEV_FLOW": sum(p.startswith("tools/") and ("dev_flow" in p.lower() or "dev-flow" in p.lower()) for p in paths),
        "MONITOR": sum(p.startswith(("tools/", "monitor/")) and "monitor" in p.lower() for p in paths),
    }

def inventory(root):
    if git(root, "branch", "--show-current") != "main" or git(root, "status", "--porcelain"):
        raise RuntimeError("Repository not clean main")
    if git(root, "rev-parse", "HEAD") != git(root, "rev-parse", "origin/main"):
        raise RuntimeError("Repository not synchronized")
    return classify(git(root, "ls-tree", "-r", "--name-only", "HEAD", "--",
                        "tools/", "monitor/", ".github/workflows/").splitlines())

def main():
    if git(MINI, "rev-parse", "HEAD") != MINI_COMMIT:
        raise RuntimeError("Mini-Kuzai reference changed")
    a, m = inventory(ROOT), inventory(MINI)
    if not all((a["WORKFLOWS"], a["GOGIT"], a["MONITOR"], m["WORKFLOWS"], m["GOGIT"], m["DEV_FLOW"])):
        raise RuntimeError("Required interface category absent")
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for prefix, counts in (("AGENTS", a), ("MINI", m)):
        for key, value in sorted(counts.items()):
            print(f"{prefix}_{key}={value}")
    print("INVENTORY_PASS=1")

if __name__ == "__main__":
    main()
