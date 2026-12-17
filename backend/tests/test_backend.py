import os
import tempfile
import unittest
from unittest.mock import patch

# Temporary test database and synthetic PDF; never use real data.
tmp = tempfile.TemporaryDirectory()
os.environ["LEGAL_DATA_DIR"] = tmp.name
os.environ["HINDSIGHT_ENABLED"] = "false"
import fitz
from fastapi.testclient import TestClient
from main import app
from services import research

class BackendTest(unittest.TestCase):
    def test_end_to_end(self):
        with TestClient(app) as api:
            with fitz.open() as pdf:
                p = pdf.new_page()
                p.insert_text((55,50),"Synthetic test record about bail procedure and evidence.\n"
                              "This fictional passage is for software testing, not legal authority.")
                raw=pdf.tobytes()
            r=api.post("/api/upload",data={"title":"Synthetic test","domain":"criminal","kind":"judgment"},
                        files={"file":("test.pdf",raw,"application/pdf")})
            self.assertEqual(r.status_code,200,r.text)
            doc=r.json()["document_id"]
            self.assertEqual(api.get("/api/cases").json()[0]["id"],doc)
            self.assertEqual(api.get("/api/statutes").json(),[])
            self.assertEqual(api.get("/api/documents/"+doc+"/pdf").status_code,200)
            source=api.get("/api/search",params={"q":"bail","domain":"criminal"}).json()[0]
            self.assertEqual(source["page"],1)
            self.assertEqual(api.get("/api/search",params={"q":"bail","domain":"family"}).json(),[])
            with patch.object(research.llm,"generate",return_value={
                "findings":[{"text":"Synthetic test finding","chunk_ids":[source["chunk_id"]]},
                            {"text":"Invalid reference","chunk_ids":[999999]}],
                "limitations":"Synthetic only"}):
                r=api.post("/api/research",json={"question":"bail","domain":"criminal"})
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(len(r.json()["findings"]),1)
                self.assertEqual(r.json()["rejected_findings"],1)
                self.assertEqual(len(api.get("/api/history").json()),1)
            with patch("services.memory.retain",return_value=None):
                r=api.post("/api/feedback",json={"correction":"Prefer page-specific references","domain":"criminal"})
                self.assertEqual(r.status_code,200,r.text)

if __name__=="__main__":
    unittest.main()
