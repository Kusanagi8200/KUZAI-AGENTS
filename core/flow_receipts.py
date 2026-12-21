"""Historical receipt consistency only; not live publication authentication."""
import re

def consistent(final, media, closure):
    try:
        if any(type(x) is not dict or type(x.get("schema_version")) is not int or x["schema_version"]!=1 for x in (final,media,closure)):
            return False
        step=final["step"]
        if type(step) is not str or re.fullmatch(r"V[0-9]+",step) is None:
            return False
        r=closure["results"]
        digest=media["media"]["sha256"]
        commit=final["source_commit"]
        return (final["command"]=="FINAL-DEV-FLOW" and final["status"]=="PUBLISHED"
            and media["step"]==step and media["publication_id"]==f"MINI-KUZAI-{step}-FINAL"
            and media["source"]["scientific_source_commit"]==commit
            and re.fullmatch(r"[a-f0-9]{40}",commit) is not None
            and media["source"]["scientific_final_receipt"]==f"automation/dev-flow/receipts/{step}-final.json"
            and closure["step_id"]==f"{step}-FINAL-DEV-FLOW-AUTO-VERIFY-001"
            and r["STEP"]==step and all(r[k]=="PASS" for k in ("FINAL_FLOW","GITHUB","LINKEDIN","MEDIA_RECEIPT","SCIENTIFIC_FINAL","YOUTUBE"))
            and media["github"]["status"]=="PUBLISHED" and media["linkedin"]["status"]=="PUBLISHED"
            and media["youtube"]["status"]=="PUBLIC"
            and re.fullmatch(r"[A-Za-z0-9_-]{11}",media["youtube"]["video_id"]) is not None
            and r["YOUTUBE_VIDEO_ID"]==media["youtube"]["video_id"]
            and re.fullmatch(r"[a-f0-9]{64}",digest) is not None and r["MEDIA_SHA256"]==digest
            and all(media["scientific_boundary"][k] is False for k in ("blind_access_authorized","training_authorized","media_is_scientific_evidence"))
            and all(r[k]=="0" for k in ("BLIND_ACCESS","TRAINING_ALLOWED","PUBLICATION_PERFORMED")))
    except (KeyError,TypeError,AttributeError):
        return False
