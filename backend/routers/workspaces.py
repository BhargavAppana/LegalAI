import json
import uuid
import fitz
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from database import db
from schemas import Domain
from services.common import workspace, row_or_404, jdump
from services import retrieval
from config import DATA_DIR

router = APIRouter(prefix="/api/workspaces", tags=["My Cases"])

class CreateWorkspace(BaseModel):
    title: str = Field(min_length=1,max_length=200)
    domain: Domain
    facts: str = Field(min_length=1,max_length=12000)

class Bookmark(BaseModel):
    document_id: str
    note: str = Field(default="",max_length=2000)

class Note(BaseModel):
    text: str = Field(min_length=1,max_length=6000)

class ResearchLink(BaseModel):
    research_id: str

@router.post("")
def create(body:CreateWorkspace):
    ident=uuid.uuid4().hex
    with db() as con:
        con.execute("INSERT INTO workspaces(id,title,domain,facts) VALUES (?,?,?,?)",
                    (ident,body.title,body.domain,body.facts))
    return workspace(ident)

@router.get("")
def listing():
    with db() as con:
        return [dict(r) for r in con.execute("SELECT * FROM workspaces ORDER BY created_at DESC,id")]

@router.get("/{workspace_id}")
def detail(workspace_id:str):
    ws=workspace(workspace_id)
    with db() as con:
        ws["bookmarks"]=[dict(r) for r in con.execute(
            "SELECT d.id AS document_id,d.title,d.citation,d.court,d.year,b.note FROM bookmarks b JOIN documents d ON d.id=b.document_id WHERE b.workspace_id=?",(workspace_id,))]
        ws["notes"]=[dict(r) for r in con.execute("SELECT * FROM case_notes WHERE workspace_id=?",(workspace_id,))]
        ws["exhibits"]=[dict(r) for r in con.execute("SELECT id,title,created_at FROM exhibits WHERE workspace_id=?",(workspace_id,))]
        ws["research"]=[dict(r) | {"response":json.loads(r["response_json"])} for r in con.execute(
            "SELECT r.id,r.question,r.response_json,r.created_at FROM workspace_research w JOIN research r ON r.id=w.research_id WHERE w.workspace_id=?",(workspace_id,))]
        for r in ws["research"]:
            del r["response_json"]
        ws["trials"]=[dict(r) for r in con.execute("SELECT id,status,mode,side,round,max_rounds,created_at FROM trials WHERE workspace_id=?",(workspace_id,))]
        ws["stress_reports"]=[dict(r) | {"report":json.loads(r["report"])} for r in con.execute("SELECT * FROM stress_reports WHERE workspace_id=?",(workspace_id,))]
    return ws

@router.post("/{workspace_id}/bookmarks")
def bookmark(workspace_id:str,body:Bookmark):
    ws=workspace(workspace_id)
    with db() as con:
        row_or_404(con,"SELECT id FROM documents WHERE id=? AND domain=?",(body.document_id,ws["domain"]),"Document not found in this domain")
        con.execute("INSERT INTO bookmarks VALUES (?,?,?) ON CONFLICT(workspace_id,document_id) DO UPDATE SET note=excluded.note",
                    (workspace_id,body.document_id,body.note))
    return {"status":"saved"}

@router.delete("/{workspace_id}/bookmarks/{document_id}")
def unbookmark(workspace_id:str,document_id:str):
    workspace(workspace_id)
    with db() as con:
        con.execute("DELETE FROM bookmarks WHERE workspace_id=? AND document_id=?",(workspace_id,document_id))
    return {"status":"removed"}

@router.post("/{workspace_id}/notes")
def note(workspace_id:str,body:Note):
    workspace(workspace_id)
    ident=uuid.uuid4().hex
    with db() as con:
        con.execute("INSERT INTO case_notes(id,workspace_id,text) VALUES (?,?,?)",(ident,workspace_id,body.text))
    return {"id":ident}

@router.post("/{workspace_id}/research")
def link_research(workspace_id:str,body:ResearchLink):
    ws=workspace(workspace_id)
    with db() as con:
        row_or_404(con,"SELECT id FROM research WHERE id=? AND domain=?",(body.research_id,ws["domain"]),"Research not found in this domain")
        con.execute("INSERT OR IGNORE INTO workspace_research VALUES (?,?)",(workspace_id,body.research_id))
    return {"status":"linked"}

@router.post("/{workspace_id}/exhibits")
def exhibit(workspace_id:str,title:str=Form(...,min_length=1,max_length=200),file:UploadFile=File(...)):
    workspace(workspace_id)
    try:
        data=file.file.read(20*1024*1024+1)
        if len(data)>20*1024*1024 or not data.startswith(b"%PDF-"):
            raise HTTPException(400,"Expected PDF under 20 MB")
        with fitz.open(stream=data,filetype="pdf") as doc:
            if len(doc)>200:
                raise HTTPException(400,"Maximum 200 pages")
            pages=[f"[Page {i+1}] {p.get_text(sort=True)}" for i,p in enumerate(doc)]
        text="\n".join(pages)
        if len("".join(p.split("]",1)[-1] for p in pages).strip())<10:
            raise HTTPException(400,"No text; OCR required")
        if len(text)>250000:
            raise HTTPException(400,"Exhibit text too long; split it into smaller files")
    except (fitz.FileDataError,RuntimeError) as exc:
        raise HTTPException(400,"Unreadable PDF") from exc
    finally:
        file.file.close()
    ident=uuid.uuid4().hex
    with db() as con:
        con.execute("INSERT INTO exhibits(id,workspace_id,title,text) VALUES (?,?,?,?)",(ident,workspace_id,title,text))
    return {"id":ident,"title":title,"pages":len(pages)}

@router.get("/{workspace_id}/exhibits/{exhibit_id}")
def read_exhibit(workspace_id:str,exhibit_id:str):
    with db() as con:
        return row_or_404(con,"SELECT id,title,text FROM exhibits WHERE id=? AND workspace_id=?",(exhibit_id,workspace_id))

@router.get("/{workspace_id}/export")
def export(workspace_id:str):
    # JSON export is lossless and can be converted to a printable brief by frontend.
    return detail(workspace_id)

@router.post("/{workspace_id}/stress-test")
def stress_test(workspace_id:str,body:Note):
    from services.stress import run
    return run(workspace_id,body.text)
