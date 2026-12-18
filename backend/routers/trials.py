from typing import Literal
import uuid
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,Field
from database import db
from schemas import Domain,Side
from services import trial_engine as engine
from services.common import row_or_404
router=APIRouter(prefix="/api/trial",tags=["Mock Trials"])

class Start(BaseModel):
    mode: Literal["custom","research","replay"]="custom"
    side: Side="applicant"
    domain: Domain|None=None
    facts: str|None=Field(default=None,max_length=12000)
    workspace_id: str|None=None
    replay_id: str|None=None
    max_rounds:int=Field(default=5,ge=1,le=15)
    witness_statement:str|None=Field(default=None,max_length=5000)

class Turn(BaseModel):
    trial_id:str
    text:str=Field(min_length=1,max_length=6000)
    chunk_ids:list[int]=Field(default_factory=list,max_length=12)

class Finish(BaseModel):
    trial_id:str
    retain_feedback:bool=False

class Replay(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    domain:Domain
    facts:str=Field(min_length=1,max_length=12000)
    issues:str=Field(min_length=1,max_length=8000)
    judgment_id:str

@router.post("/replays")
def create_replay(body:Replay):
    """Curator supplies outcome-free facts; linked indexed judgment stays on server."""
    with db() as con:
        doc=row_or_404(con,"SELECT id,year FROM documents WHERE id=? AND domain=? AND kind='judgment'",(body.judgment_id,body.domain),"Indexed judgment not found")
        if not doc["year"]:
            raise HTTPException(400,"Replay judgment needs a decision year")
        ident=uuid.uuid4().hex
        con.execute("INSERT INTO replays VALUES (?,?,?,?,?,?,?)",(ident,body.title,body.domain,body.facts,body.issues,body.judgment_id,doc["year"]))
    return {"id":ident,"title":body.title,"domain":body.domain}

@router.get("/replays")
def list_replays():
    with db() as con:
        return [dict(r) for r in con.execute("SELECT id,title,domain,facts,issues FROM replays")]

@router.post("/start")
def start(body:Start):
    return engine.start(body)

@router.post("/argue")
def argue(body:Turn):
    return engine.argue(body.trial_id,"argument",body.text,body.chunk_ids)

@router.post("/objection")
def objection(body:Turn):
    return engine.argue(body.trial_id,"objection",body.text,body.chunk_ids)

@router.post("/witness")
def witness(body:Turn):
    return engine.argue(body.trial_id,"witness",body.text,body.chunk_ids)

@router.post("/finish")
def finish(body:Finish):
    return engine.finish(body.trial_id,body.retain_feedback)

@router.get("/history")
def history():
    with db() as con:
        return [dict(r) for r in con.execute("SELECT id,workspace_id,domain,mode,side,status,round,max_rounds,created_at FROM trials ORDER BY created_at DESC LIMIT 100")]

@router.get("/report")
def report(trial_id:str):
    t=engine.public_trial(engine.trial(trial_id))
    if t["status"]!="finished":
        raise HTTPException(409,"Trial still active")
    return t["report"]

@router.get("/analytics")
def analytics(domain:Domain|None=None):
    import json
    with db() as con:
        q="SELECT id,domain,created_at,report FROM trials WHERE status='finished'"
        rows=con.execute(q+(" AND domain=?" if domain else "")+" ORDER BY created_at,id",([domain] if domain else [])).fetchall()
    return [{"trial_id":r["id"],"domain":r["domain"],"created_at":r["created_at"],
             "scores":json.loads(r["report"])["scores"],"overall":json.loads(r["report"])["overall"]} for r in rows]

@router.get("/{trial_id}/search")
def search(trial_id:str,q:str=Query(...,min_length=2,max_length=2000)):
    return engine.search(engine.trial(trial_id),q)

@router.get("/{trial_id}")
def get_trial(trial_id:str):
    return engine.public_trial(engine.trial(trial_id))
