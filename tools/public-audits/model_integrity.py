"""Verify staged model without changing the running service."""
import hashlib
from pathlib import Path
p=Path("/opt/llm/models/Qwen3.5-9B-Q4_K_M.gguf")
size=p.stat().st_size if p.is_file() and not p.is_symlink() else 0
ok=0
if size==5627044256:
    with p.open("rb") as f:
        ok=int(hashlib.file_digest(f,"sha256").hexdigest()=="cd76ec205963b3b33350093e6904d9de16c4e666fd104e1f632d25c7f15f2a13")
print("##### SECTION RESULTS FOR ASSISTANT ######")
print("MODEL_SIZE_PASS="+str(int(size==5627044256)))
print("MODEL_SHA256_PASS="+str(ok))
