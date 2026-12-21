import unittest
from core.flow_receipts import consistent

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.f=dict(schema_version=1,step="V86",command="FINAL-DEV-FLOW",status="PUBLISHED",source_commit="a"*40)
        self.m=dict(schema_version=1,step="V86",publication_id="MINI-KUZAI-V86-FINAL",source=dict(scientific_source_commit="a"*40,scientific_final_receipt="automation/dev-flow/receipts/V86-final.json"),media=dict(sha256="b"*64),github=dict(status="PUBLISHED"),linkedin=dict(status="PUBLISHED"),youtube=dict(status="PUBLIC",video_id="abcdefghijk"),scientific_boundary=dict(blind_access_authorized=False,training_authorized=False,media_is_scientific_evidence=False))
        self.c=dict(schema_version=1,step_id="V86-FINAL-DEV-FLOW-AUTO-VERIFY-001",results=dict.fromkeys(("FINAL_FLOW","GITHUB","LINKEDIN","MEDIA_RECEIPT","SCIENTIFIC_FINAL","YOUTUBE"),"PASS"))
        self.c["results"].update(STEP="V86",YOUTUBE_VIDEO_ID="abcdefghijk",MEDIA_SHA256="b"*64,BLIND_ACCESS="0",TRAINING_ALLOWED="0",PUBLICATION_PERFORMED="0")
    def check(self):
        return consistent(self.f,self.m,self.c)
    def test_valid(self):
        self.assertTrue(self.check())
    def test_wrong_commit(self):
        self.f["source_commit"]="c"*40
        self.assertFalse(self.check())
    def test_wrong_media(self):
        self.m["media"]["sha256"]="c"*64
        self.assertFalse(self.check())
    def test_training(self):
        self.m["scientific_boundary"]["training_authorized"]=True
        self.assertFalse(self.check())
    def test_missing(self):
        del self.c["results"]["LINKEDIN"]
        self.assertFalse(self.check())
