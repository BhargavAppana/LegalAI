import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import fitz
from fastapi.testclient import TestClient
if "main" not in sys.modules:
    tmp=tempfile.TemporaryDirectory()
    os.environ["LEGAL_DATA_DIR"]=tmp.name
    os.environ["HINDSIGHT_ENABLED"]="false"
    os.environ["SEMANTIC_ENABLED"]="false"
from main import app
from services import llm, memory

def pdf_bytes(text):
    with fitz.open() as pdf:
        page=pdf.new_page()
        page.insert_textbox(fitz.Rect(40,40,550,750),text,fontsize=11)
        return pdf.tobytes()

def mock_model(prompt):
    if "Evaluate only" in prompt:
        return {"scores":{"reasoning":80,"citation_usage":50,"evidence_usage":65,"rebuttal":72,"clarity":85},
                "strengths":["Clear"],"improvements":["Cite passages"],"research_questions":["Find a relevant precedent"]}
    if "Compare the user's" in prompt:
        return {"comparison":"Synthetic comparison","chunk_ids":[]}
    if "stress-test" in prompt:
        return {"claims":[{"claim":"Unsupported test claim","challenge":"Need authority","assessment":"supported","chunk_ids":[9999999]}],"research_questions":["Verify"]}
    if "legal research assistant" in prompt:
        import json
        data=json.loads(prompt[prompt.index('{"question"'):])
        return {"findings":[{"text":"Synthetic source found","chunk_ids":[data["evidence"][0]["chunk_id"]]},{"text":"fake","chunk_ids":[9999999]}],"limitations":"test"}
    return {"text":"Fictional challenge: explain your evidence.","chunk_ids":[]}

class V2(unittest.TestCase):
    def upload(self,api,title,year,domain="criminal",kind="judgment"):
        r=api.post("/api/upload",data={"title":title,"domain":domain,"kind":kind,"year":year},
                   files={"file":("fake.pdf",pdf_bytes(f"{title} synthetic bail record. This is fictional software testing text with sufficient words for the indexing operation."),"application/pdf")})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["document_id"]
    def test_workflow(self):
        with TestClient(app) as api, patch.object(llm,"generate",side_effect=mock_model):
            old=self.upload(api,"Earlier authority",2015)
            withheld=self.upload(api,"Withheld actual outcome",2022)
            other=self.upload(api,"Family authority",2010,"family")
            ws=api.post("/api/workspaces",json={"title":"Practice","domain":"criminal","facts":"Fictional bail issue"}).json()["id"]
            self.assertEqual(api.post(f"/api/workspaces/{ws}/bookmarks",json={"document_id":other}).status_code,404)
            self.assertEqual(api.post(f"/api/workspaces/{ws}/bookmarks",json={"document_id":old,"note":"Review"}).status_code,200)
            self.assertEqual(api.post(f"/api/workspaces/{ws}/notes",json={"text":"Review facts"}).status_code,200)
            self.assertEqual(api.post(f"/api/workspaces/{ws}/exhibits",data={"title":"Fictional exhibit"},files={"file":("e.pdf",pdf_bytes("Private fictional exhibit with enough textual content for the test."),"application/pdf")}).status_code,200)
            research=api.post("/api/research",json={"question":"bail","domain":"criminal","workspace_id":ws})
            self.assertEqual(research.status_code,200,research.text)
            self.assertEqual(research.json()["rejected_findings"],1)
            export=api.get("/api/research/"+research.json()["research_id"]+"/export")
            self.assertEqual(export.status_code,200,export.text)
            self.assertIn("Legal research brief",export.text)
            pdf=api.get("/api/research/"+research.json()["research_id"]+"/pdf")
            self.assertEqual(pdf.status_code,200,pdf.text[:100])
            with fitz.open(stream=pdf.content,filetype="pdf") as parsed:
                self.assertIn("Research brief",parsed[0].get_text())
            self.assertEqual(api.post("/api/research",json={"question":"bail","domain":"family","workspace_id":ws}).status_code,400)
            detail=api.get(f"/api/workspaces/{ws}").json()
            self.assertEqual(len(detail["research"]),1)
            self.assertEqual(len(detail["exhibits"]),1)
            self.assertEqual(api.get("/api/search",params={"q":"fictional exhibit","domain":"criminal"}).status_code,200)
            stress=api.post(f"/api/workspaces/{ws}/stress-test",json={"text":"bail contention"})
            self.assertEqual(stress.status_code,200,stress.text)
            self.assertEqual(stress.json()["nodes"][0]["assessment"],"unsupported")
            with patch.object(memory,"enabled",return_value=True),patch.object(memory,"recall",return_value=["Previously weak citations"]),patch.object(memory,"retain") as retain:
                start=api.post("/api/trial/start",json={"mode":"research","workspace_id":ws,"max_rounds":3,"witness_statement":"I saw a fictional event."})
                self.assertEqual(start.status_code,200,start.text)
                t=start.json()
                self.assertEqual(t["practice_focus"],["Previously weak citations"])
                self.assertIn(research.json()["research_id"],t["resources"]["research_ids"])
                tid=t["id"]
                self.assertEqual(api.post("/api/trial/argue",json={"trial_id":tid,"text":"bail argument","chunk_ids":[999999]}).status_code,400)
                turn=api.post("/api/trial/argue",json={"trial_id":tid,"text":"bail argument","chunk_ids":[research.json()["sources"][0]["chunk_id"]]})
                self.assertEqual(turn.status_code,200,turn.text)
                self.assertEqual(turn.json()["round"],1)
                self.assertEqual([m["role"] for m in turn.json()["transcript"]][-3:],["user","opposing_counsel","judge"])
                self.assertEqual(api.post("/api/trial/witness",json={"trial_id":tid,"text":"What did you see?"}).status_code,200)
                self.assertEqual(api.post("/api/trial/objection",json={"trial_id":tid,"text":"Question assumes facts"}).status_code,200)
                self.assertEqual(api.post("/api/trial/argue",json={"trial_id":tid,"text":"extra round"}).status_code,409)
                finish=api.post("/api/trial/finish",json={"trial_id":tid,"retain_feedback":True})
                self.assertEqual(finish.status_code,200,finish.text)
                self.assertEqual(finish.json()["report"]["overall"],70)
                self.assertEqual(finish.json()["memory_status"],"accepted")
                self.assertTrue(any(r["trial_id"]==tid for r in api.get("/api/trial/analytics").json()))
                retain.assert_called_once()
                self.assertNotIn("Fictional bail issue",retain.call_args.args[1])
                self.assertEqual(api.post("/api/trial/finish",json={"trial_id":tid,"retain_feedback":True}).status_code,200)
                retain.assert_called_once()
            replay=api.post("/api/trial/replays",json={"title":"Blind exercise","domain":"criminal","facts":"Fictional bail facts","issues":"Reasoning","judgment_id":withheld})
            self.assertEqual(replay.status_code,200,replay.text)
            r=api.post("/api/trial/start",json={"mode":"replay","replay_id":replay.json()["id"]})
            self.assertEqual(r.status_code,200,r.text)
            rid=r.json()["id"]
            ret=api.get(f"/api/trial/{rid}/search",params={"q":"bail"}).json()
            self.assertIn(old,[p["document_id"] for p in ret])
            self.assertNotIn(withheld,[p["document_id"] for p in ret])
            withhold_id=next(p["chunk_id"] for p in api.get("/api/search",params={"q":"withheld"}).json() if p["document_id"]==withheld)
            self.assertEqual(api.post("/api/trial/argue",json={"trial_id":rid,"text":"bail","chunk_ids":[withhold_id]}).status_code,400)
            self.assertEqual(api.post("/api/trial/argue",json={"trial_id":rid,"text":"bail"}).status_code,200)
            report=api.post("/api/trial/finish",json={"trial_id":rid})
            self.assertEqual(report.status_code,200,report.text)
            self.assertEqual(report.json()["report"]["historical_judgment"]["id"],withheld)
    def test_model_failure_and_auth(self):
        with TestClient(app) as api:
            r=api.post("/api/trial/start",json={"mode":"custom","domain":"criminal","facts":"fictional case"})
            tid=r.json()["id"]
            with patch.object(llm,"generate",side_effect=RuntimeError("offline")):
                self.assertEqual(api.post("/api/trial/argue",json={"trial_id":tid,"text":"test argument"}).status_code,502)
            self.assertEqual(api.get("/api/trial/"+tid).json()["round"],0)
            with patch.dict(os.environ,{"LOCAL_API_TOKEN":"test-only"}):
                self.assertEqual(api.get("/api/health").status_code,401)
                self.assertEqual(api.get("/api/health",headers={"Authorization":"Bearer test-only"}).status_code,200)

    def test_openapi_and_validation(self):
        with TestClient(app) as api:
            spec=api.get("/openapi.json").json()
            self.assertIn("/api/trial/start",spec["paths"])
            self.assertIn("/api/workspaces/{workspace_id}/stress-test",spec["paths"])
            self.assertEqual(api.post("/api/trial/start",json={"mode":"custom","domain":"other","facts":"test"}).status_code,422)
            self.assertEqual(api.post("/api/upload",data={"title":"invalid","domain":"criminal","kind":"judgment"},
                files={"file":("invalid.pdf",b"not pdf","application/pdf")}).status_code,400)
            self.assertEqual(api.get("/api/search",params={"q":'" OR * --',"domain":"criminal"}).status_code,200)

    def test_semantic_rank_fusion_filters(self):
        from services import retrieval,semantic
        with TestClient(app) as api:
            doc=self.upload(api,"Semantic dedicated old source",2005)
            excluded=self.upload(api,"Semantic dedicated withheld source",2020)
            active=retrieval.document_passages(doc)[0]["chunk_id"]
            blocked=retrieval.document_passages(excluded)[0]["chunk_id"]
            with patch.object(semantic,"enabled",return_value=True),patch.object(semantic,"rank",return_value=[blocked,active]):
                results=retrieval.search_passages("semantic dedicated","criminal",exclude=[excluded],before_year=2010)
                self.assertIn(active,[p["chunk_id"] for p in results])
                self.assertNotIn(blocked,[p["chunk_id"] for p in results])
