"""Read-only documentation and repository audit."""
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

def check_document(text):
    headings = []
    fenced = False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"^#{1,6} ", line):
            headings.append(line)
    return {
        "DOC_DASH_PASS": int(not any(chr(n) in text for n in (8211, 8212))),
        "DOC_HEADINGS_PASS": int(bool(headings) and all(re.fullmatch(r"#{1,6} \*\*`[^`]+`\*\*", h) for h in headings)),
        "DOC_SIGNATURE_PASS": int(text.rstrip().endswith("##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**")),
        "DOC_BADGES_PASS": int(all("![" + name + "]" in text for name in ("GITHUB", "KUZAI-AGENTS", "PYTHON", "EXTENSA", "QWEN4-35B-A3B", "CUDA", "GOGIT", "GITHUB ACTIONS", "SELF-HOSTED", "STEP 04"))),
    }

def main():
    metrics = check_document((REPO / "README.md").read_text(encoding="utf-8"))
    status = subprocess.check_output(["git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=all"], text=True)
    metrics["WORKTREE_CLEAN"] = int(not status.strip())
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for key, value in sorted(metrics.items()):
        print(f"{key}={value}")

if __name__ == "__main__":
    main()
