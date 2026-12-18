import json
import os
import secrets
import uuid
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, HttpUrl
from config import DATA_DIR, ORIGINS
from database import db, init_v2
from services.ingestion import ingest_pdf, MAX_PDF_SIZE
from services import memory, retrieval, research

Domain = Literal["criminal", "family"]
Kind = Literal["judgment", "statute"]

@asynccontextmanager
async def lifespan(app):
    init_v2()
    yield

bearer=HTTPBearer(auto_error=False)
def authorize(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    expected=os.getenv("LOCAL_API_TOKEN","")
    if expected and (credentials is None or not secrets.compare_digest(credentials.credentials.encode(),expected.encode())):
        raise HTTPException(401,"Missing or invalid API token",headers={"WWW-Authenticate":"Bearer"})

app = FastAPI(title="Legal AI", version="2.0.0", lifespan=lifespan,dependencies=[Depends(authorize)])
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in ORIGINS],
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type","Authorization"])

class ResearchRequest(BaseModel):
    workspace_id: str | None = None
    question: str = Field(min_length=3, max_length=6000)
    domain: Domain

class FeedbackRequest(BaseModel):
    correction: str = Field(min_length=3, max_length=3000)
    domain: Domain
    research_id: str | None = None

@app.get("/")
def root():
    return {"message":"Legal AI backend running", "docs":"/docs"}

@app.get("/api/health")
def health():
    with db() as con:
        count = con.execute("SELECT count(*) FROM documents").fetchone()[0]
    return {"status":"ok","indexed_documents":count,"memory_enabled":memory.enabled()}

@app.post("/api/upload")
def upload(file: UploadFile = File(...), title: str = Form(..., min_length=1, max_length=300),
           domain: Domain = Form(...), kind: Kind = Form(...),
           court: str | None = Form(None), year: int | None = Form(None),
           citation: str | None = Form(None), source_url: HttpUrl | None = Form(None)):
    try:
        data = file.file.read(MAX_PDF_SIZE + 1)
        return ingest_pdf(data,title,domain,kind,court,year,citation,
                          str(source_url) if source_url else None)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    finally:
        file.file.close()

def documents(domain: Domain | None = None, kind: Kind | None = None,
              q: str = Query("", max_length=300), limit: int = Query(50, ge=1, le=100),
              offset: int = Query(0, ge=0)):
    filters, params = [], []
    if domain:
        filters.append("domain=?")
        params.append(domain)
    if kind:
        filters.append("kind=?")
        params.append(kind)
    if q:
        filters.append("(title LIKE ? OR citation LIKE ?)")
        params.extend([f"%{q}%"]*2)
    sql = "SELECT id,title,domain,kind,court,year,citation,source_url FROM documents"
    if filters:
        sql += " WHERE " + " AND ".join(filters)
    sql += " ORDER BY indexed_at DESC,id LIMIT ? OFFSET ?"
    with db() as con:
        return [dict(r) for r in con.execute(sql, params+[limit,offset]).fetchall()]

@app.get("/api/cases")
def cases(domain: Domain | None = None, q: str = Query("",max_length=300),
          limit: int = Query(50,ge=1,le=100),offset: int = Query(0,ge=0)):
    return documents(domain,"judgment",q,limit,offset)

@app.get("/api/statutes")
def statutes(domain: Domain | None = None, q: str = Query("",max_length=300),
             limit: int = Query(50,ge=1,le=100),offset: int = Query(0,ge=0)):
    return documents(domain,"statute",q,limit,offset)

@app.get("/api/cases/{doc_id}")
@app.get("/api/statutes/{doc_id}")
def document(doc_id: str):
    with db() as con:
        row = con.execute("""SELECT id,title,domain,kind,court,year,citation,source_url
                            FROM documents WHERE id=?""",(doc_id,)).fetchone()
    if not row:
        raise HTTPException(404,"Document not found")
    return dict(row) | {"pdf_url":f"/api/documents/{doc_id}/pdf"}

@app.get("/api/documents/{doc_id}/pdf")
def pdf(doc_id: str):
    with db() as con:
        row = con.execute("SELECT filename FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not row:
        raise HTTPException(404,"Document not found")
    path = DATA_DIR / "pdfs" / row["filename"]
    if not path.is_file():
        raise HTTPException(404,"PDF is missing")
    return FileResponse(path, media_type="application/pdf")

@app.get("/api/search")
def search(q: str = Query(...,min_length=2,max_length=6000),
           domain: Domain = "criminal"):
    return retrieval.search_passages(q,domain)

@app.post("/api/research")
def create_research(body: ResearchRequest):
    if body.workspace_id:
        from services.common import workspace
        ws = workspace(body.workspace_id)
        if ws["domain"] != body.domain:
            raise HTTPException(400,"Workspace domain mismatch")
    try:
        result = research.run_research(body.question,body.domain)
    except Exception as e:
        raise HTTPException(502,"Research model failed. Check your model/API configuration and quota.") from e
    research_id = uuid.uuid4().hex
    result["research_id"] = research_id
    with db() as con:
        con.execute("INSERT INTO research(id,domain,question,response_json) VALUES (?,?,?,?)",
                    (research_id,body.domain,body.question,json.dumps(result)))
        if body.workspace_id:
            con.execute("INSERT INTO workspace_research VALUES (?,?)",(body.workspace_id,research_id))
    return result

@app.get("/api/history")
def history(domain: Domain | None = None):
    with db() as con:
        sql = "SELECT * FROM research"
        args = []
        if domain:
            sql += " WHERE domain=?"
            args.append(domain)
        rows = con.execute(sql+" ORDER BY created_at DESC LIMIT 100",args).fetchall()
    return [{"id":r["id"],"domain":r["domain"],"question":r["question"],
             "created_at":r["created_at"],"response":json.loads(r["response_json"])} for r in rows]

@app.post("/api/feedback")
def feedback(body: FeedbackRequest):
    feedback_id = uuid.uuid4().hex
    with db() as con:
        if body.research_id and not con.execute(
            "SELECT 1 FROM research WHERE id=? AND domain=?", (body.research_id,body.domain)).fetchone():
            raise HTTPException(404,"Research session not found in this domain")
        con.execute("INSERT INTO feedback(id,domain,research_id,correction,memory_status) VALUES (?,?,?,?,?)",
                    (feedback_id,body.domain,body.research_id,body.correction,"pending"))
    try:
        memory.retain(body.domain, "Researcher feedback; not authoritative legal evidence: " + body.correction)
        status = "accepted"
    except Exception:
        status = "failed"
    with db() as con:
        con.execute("UPDATE feedback SET memory_status=? WHERE id=?", (status,feedback_id))
    if status == "failed":
        raise HTTPException(503, "Feedback saved locally, but Hindsight did not accept it. Check configuration.")
    return {"feedback_id":feedback_id,"memory_status":status,"bank_id":memory.bank_id(body.domain)}

@app.get("/api/memory")
def recall_memory(q: str = Query(..., min_length=2,max_length=3000),domain: Domain="criminal"):
    try:
        if not memory.enabled():
            raise RuntimeError("Disabled")
        return {"bank_id":memory.bank_id(domain),"memories":memory.recall(domain,q)}
    except Exception as e:
        raise HTTPException(503,"Hindsight unavailable or disabled. Check .env.") from e

@app.post("/api/memory/reflect")
def reflect_memory(body: ResearchRequest):
    try:
        return {"reflection":memory.reflect(body.domain,body.question),
                "notice":"Memory reflection is not verified legal evidence."}
    except Exception as e:
        raise HTTPException(503,"Hindsight unavailable or disabled. Check .env.") from e

from routers import workspaces, trials, catalogue
app.include_router(workspaces.router)
app.include_router(trials.router)
app.include_router(catalogue.router)

@app.get("/api/research/{research_id}/export",tags=["Research"])
def export_research(research_id:str):
    from services.common import row_or_404
    from fastapi.responses import PlainTextResponse
    with db() as con:
        row=row_or_404(con,"SELECT * FROM research WHERE id=?",(research_id,),"Research not found")
    result=json.loads(row["response_json"])
    lines=["# Legal research brief", "", row["question"], "", "## Findings"]
    for f in result.get("findings",[]):
        lines.extend(["",f"- {f['text']} (source IDs: {', '.join(map(str,f['chunk_ids']))})"])
    lines.extend(["","## Sources"])
    for s in result.get("sources",[]):
        lines.extend(["",f"- [{s['chunk_id']}] {s['title']} — PDF page {s['page']}",
                      f"  {s.get('source_url') or s.get('pdf_url','')}","",s["text"]])
    lines.extend(["","## Limitations",result.get("limitations",""),result.get("notice","Research aid only; verify sources.")])
    return PlainTextResponse("\n".join(lines),media_type="text/markdown",
        headers={"Content-Disposition":f'attachment; filename="research-{research_id}.md"'})

@app.get("/api/research/{research_id}/pdf",tags=["Research"])
def export_research_pdf(research_id:str):
    import fitz
    import textwrap
    from fastapi.responses import Response
    markdown=export_research(research_id).body.decode("utf-8")
    # PDF text uses a built-in Latin font. Markdown export retains all original Unicode.
    lines=[]
    for line in markdown.splitlines():
        lines.extend(textwrap.wrap(line,width=90,replace_whitespace=False,drop_whitespace=True) or [""])
    with fitz.open() as pdf:
        for offset in range(0,len(lines),46):
            page=pdf.new_page(width=595,height=842)
            page.insert_text((42,35),"Legal AI | Research brief",fontsize=12)
            for i,line in enumerate(lines[offset:offset+46]):
                page.insert_text((42,62+i*16),line,fontsize=9,fontname="helv")
            page.insert_text((42,817),f"Page {offset//46+1} | AI research aid; verify sources",fontsize=9)
        data=pdf.tobytes()
    return Response(data,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="research-{research_id}.pdf"'})
