#!/usr/bin/python3
"""Installed only after explicit deployment qualification."""
import os
import stat
import sys
from pathlib import Path

ROOT = Path("/root/GitHub-KUZAI-AGENTS/KUZAI-AGENTS")

def protected(path, directory):
    st = path.lstat()
    return ((stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))
            and st.st_uid == 0 and not st.st_mode & 0o022)

def main():
    if os.geteuid() != 0 or len(sys.argv) != 4:
        return 1
    if not all(protected(p, True) for p in (ROOT, *ROOT.parents)):
        return 1
    for name in ("core", "tools"):
        for base, dirs, files in os.walk(ROOT / name, followlinks=False):
            if not protected(Path(base), True):
                return 1
            if any(not protected(Path(base) / d, True) for d in dirs):
                return 1
            if any(not protected(Path(base) / f, False) for f in files):
                return 1
    sys.path.insert(0, str(ROOT))
    from tools.final_runtime_binding import check as evaluate_request
    if evaluate_request(*sys.argv[1:]) is not True:
        return 1
    print("FINAL_GATE=PASS")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(1)
