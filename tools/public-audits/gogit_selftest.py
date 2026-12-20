import subprocess
import sys
from pathlib import Path

repo = Path(__file__).resolve().parents[2]

result = subprocess.run(
    [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
    cwd=repo,
    capture_output=True,
)

if result.returncode:
    sys.exit(1)

print("##### SECTION RESULTS FOR ASSISTANT ######")
print("SELFTEST_PASS=1")
print("SELFTEST_FAIL=0")
