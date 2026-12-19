import json
import uuid
from database import db
from fastapi import HTTPException
from services import retrieval, memory
from services.common import row_or_404, jdump, model_json, validate_ids
from services.common import workspace

ROLE_RULES = {
    "opposing_counsel":"Challenge the user's claims, distinguish counterarguments from law, and ask for missing evidence. Search results are independent of user's saved research.",
    "judge":"Act as a neutral fictional practice judge. Ask a focused question about reasoning or evidence; do not predict outcomes or give a real ruling.",
    "witness":"Roleplay only the fictional witness statement supplied. Do not invent new facts. If a detail is absent say you do not know.",
}
NOTICE="Educational simulation only; source IDs checked, legal interpretation and advocacy scores are not professionally validated."

def trial(trial_id):
    with db() as con:
        return row_or_404(con,"SELECT * FROM trials WHERE id=?",(trial_id,),"Trial not found")

def messages(trial_id):
    with db() as con:
        return [dict(r)|{"sources":json.loads(r["sources"])} for r in con.execute("SELECT * FROM trial_messages WHERE trial_id=? ORDER BY id",(trial_id,))]

def public_trial(t):
    result={k:v for k,v in t.items() if k not in {"snapshot","report"}}
    snapshot=json.loads(t["snapshot"])
    result["memory_status_at_start"]=snapshot.get("memory_status")
    result["practice_focus"]=snapshot.get("practice_focus",[])
    result["research_questions"]=snapshot.get("research_questions",[])
    result["transcript"]=messages(t["id"])
    result["resources"]={"bookmarks":snapshot.get("bookmarks",[]),"notes":snapshot.get("notes",[]),
                         "exhibits":[{"id":e["id"],"title":e["title"]} for e in snapshot.get("exhibits",[])],
                         "research_ids":snapshot.get("research_ids",[]),"research_chunk_ids":snapshot.get("research_chunk_ids",[])}
    result["notice"]=NOTICE
    if t["report"]:
        result["report"]=json.loads(t["report"])
    return result

def snapshot_workspace(ws_id):
    with db() as con:
        bookmarks=[dict(r) for r in con.execute("SELECT document_id,note FROM bookmarks WHERE workspace_id=?",(ws_id,))]
        notes=[r["text"] for r in con.execute("SELECT text FROM case_notes WHERE workspace_id=? ORDER BY created_at DESC LIMIT 20",(ws_id,))]
        exhibits=[dict(r) for r in con.execute("SELECT id,title,substr(text,1,6000) AS text FROM exhibits WHERE workspace_id=? LIMIT 10",(ws_id,))]
        research=[dict(r) for r in con.execute("SELECT r.id,r.question,r.response_json FROM research r JOIN workspace_research w ON w.research_id=r.id WHERE w.workspace_id=? ORDER BY r.created_at DESC LIMIT 15",(ws_id,))]
    # Import only vetted cited chunk IDs and research questions, not model-generated law.
    ids=[]
    for r in research:
        for src in json.loads(r["response_json"]).get("sources",[]):
            if type(src.get("chunk_id")) is int:
                ids.append(src["chunk_id"])
    return {"bookmarks":bookmarks,"notes":notes,"exhibits":exhibits,
            "research_ids":[r["id"] for r in research],"research_questions":[r["question"] for r in research],
            "research_chunk_ids":list(dict.fromkeys(ids))[:40]}

def start(body):
    ws=workspace(body.workspace_id) if body.workspace_id else None
    replay=None
    if body.mode=="replay":
        if body.workspace_id:
            raise HTTPException(400,"Replay cannot import a workspace (avoids answer leakage)")
        if not body.replay_id:
            raise HTTPException(400,"Replay ID required")
        with db() as con:
            replay=row_or_404(con,"SELECT * FROM replays WHERE id=?",(body.replay_id,),"Replay not found")
        domain=replay["domain"]
        facts=replay["facts"]+"\nIssues: "+replay["issues"]
        snap={}
    elif body.mode=="research":
        if not ws:
            raise HTTPException(400,"Research mode needs a workspace")
        domain=ws["domain"]
        facts=ws["facts"]
        snap=snapshot_workspace(ws["id"])
    else:
        if ws or body.replay_id:
            raise HTTPException(400,"Use research or replay mode for linked cases")
        if not body.facts or not body.domain:
            raise HTTPException(400,"Custom mode requires case facts and domain")
        domain=body.domain
        facts=body.facts
        snap={}
    if body.domain and body.domain!=domain:
        raise HTTPException(400,"Domain mismatch")
    if body.mode=="replay":
        # No prior practice memory may be carried into blind replay.
        snap["memory_status"]="withheld_for_replay"
        snap["excluded_judgment"]=replay["judgment_id"]
        snap["cutoff_year"]=replay["cutoff_year"]
    elif memory.enabled():
        try:
            # No confidential factual context needed to recall practice preferences.
            recalled=memory.recall(domain,"Advocacy coaching weaknesses and practice preferences")
            snap["practice_focus"]=[str(x)[:500] for x in recalled[:5]]
            snap["memory_status"]="ok"
        except Exception:
            snap["memory_status"]="unavailable"
    else:
        snap["memory_status"]="disabled"
    if body.witness_statement:
        snap["witness_statement"]=body.witness_statement
    ident=uuid.uuid4().hex
    with db() as con:
        con.execute("""INSERT INTO trials(id,workspace_id,domain,mode,side,facts,snapshot,replay_id,max_rounds)
          VALUES (?,?,?,?,?,?,?,?,?)""",(ident,ws["id"] if ws else None,domain,body.mode,body.side,facts,jdump(snap),body.replay_id if replay else None,body.max_rounds))
        con.execute("INSERT INTO trial_messages(trial_id,role,text,round,event) VALUES (?,?,?,?,?)",
                    (ident,"judge","This is a simulated hearing. Counsel, present your opening argument.",0,"opening"))
    return public_trial(trial(ident))

def search(t,query,limit=8):
    snap=json.loads(t["snapshot"])
    return retrieval.search_passages(query,t["domain"],limit,
        exclude=[snap["excluded_judgment"]] if snap.get("excluded_judgment") else [],
        before_year=snap.get("cutoff_year"))

def call_role(role,t,user_text,history,evidence,event):
    snap=json.loads(t["snapshot"])
    payload={"facts":t["facts"],"user_side":t["side"],"event":event,"user_argument":user_text,
             "transcript":[{"role":m["role"],"text":m["text"][:2200],"cited_chunk_ids":[s["chunk_id"] for s in m.get("sources",[])]} for m in history[-14:]],
             "evidence":evidence,
             "practice_focus":snap.get("practice_focus",[]) if role=="opposing_counsel" else []}
    # Opposing counsel does not get private user research notes. Exhibits are a shared record for the demo.
    payload["exhibits"]=snap.get("exhibits",[])
    if role=="witness":
        payload["fictional_statement"]=snap.get("witness_statement","")
        payload["evidence"]=[]
        evidence=[]
    instructions=ROLE_RULES[role]+"""
Return JSON {"text":"response","chunk_ids":[]}. Use only supplied source IDs for legal claims,
no unsourced case names or statutes. If no relevant authorities are supplied, ask a question
or explicitly say the law could not be verified. Never invent evidence or impersonate a real judge.
"""
    result=model_json(instructions,payload)
    if not isinstance(result,dict) or not isinstance(result.get("text"),str) or not result["text"].strip():
        raise ValueError("Invalid model response")
    refs=validate_ids(result.get("chunk_ids",[]),evidence)
    if refs is None:
        return {"role":role,"text":"A model response was withheld because it referenced unavailable evidence. Please continue with the available record.","sources":[]}
    return {"role":role,"text":result["text"][:5000],"sources":refs}

def argue(trial_id,event,text,chunk_ids=None):
    t=trial(trial_id)
    if t["status"]!="active" or t["round"]>=t["max_rounds"]:
        raise HTTPException(409,"Trial finished or round limit reached")
    snap=json.loads(t["snapshot"])
    if event=="witness" and not snap.get("witness_statement"):
        raise HTTPException(400,"No fictional witness statement was supplied")
    history=messages(trial_id)
    # Independent corpus search for opposing counsel. User-selected evidence is supplied to judge separately.
    evidence=search(t,text+" "+t["facts"][:1000])
    chosen=retrieval.by_ids(chunk_ids or [],t["domain"])
    if len(chosen)!=len(set(chunk_ids or [])):
        raise HTTPException(400,"Unknown or out-of-domain evidence")
    if t["mode"]=="replay" and any(p["document_id"]==snap.get("excluded_judgment") or not p["year"] or p["year"]>=snap["cutoff_year"] for p in chosen):
        raise HTTPException(400,"Selected evidence is not permitted in this replay")
    user_message={"role":"user","text":text,"sources":chosen}
    combined=list({p["chunk_id"]:p for p in evidence+chosen}.values())
    roles={"argument":["opposing_counsel","judge"],"objection":["judge"],"witness":["witness"]}[event]
    replies=[]
    try:
        for role in roles:
            reply=call_role(role,t,text,history+[user_message]+replies,combined if role=="judge" else evidence,event)
            replies.append(reply)
    except Exception as exc:
        import traceback

        print("AI SIMULATION ERROR:", type(exc).__name__)
        traceback.print_exc()

        raise HTTPException(
            502,
            "AI simulation failed; no turn was saved. Check model configuration."
        ) from exc
    # Optimistic version check prevents concurrent turns overwriting state.
    with db() as con:
        changed=con.execute("UPDATE trials SET round=round+1,version=version+1 WHERE id=? AND version=? AND status='active' AND round<max_rounds",(trial_id,t["version"])).rowcount
        if changed!=1:
            raise HTTPException(409,"Trial changed; reload before trying again")
        new_round=t["round"]+1
        con.execute("INSERT INTO trial_messages(trial_id,role,text,sources,round,event) VALUES (?,?,?,?,?,?)",(trial_id,"user",text,jdump(chosen),new_round,event))
        for r in replies:
            con.execute("INSERT INTO trial_messages(trial_id,role,text,sources,round,event) VALUES (?,?,?,?,?,?)",
                        (trial_id,r["role"],r["text"],jdump(r["sources"]),new_round,event))
    return public_trial(trial(trial_id))

METRICS=["reasoning","citation_usage","evidence_usage","rebuttal","clarity"]

def finish(trial_id,retain_feedback=False):
    t=trial(trial_id)
    if t["status"]=="finished":
        return public_trial(t)
    history=messages(trial_id)
    if not any(m["role"]=="user" for m in history):
        raise HTTPException(409,"Submit at least one practice argument")
    try:
        value=model_json("""Evaluate only the user's advocacy in this simulated hearing. Return JSON:
{"scores":{"reasoning":0,"citation_usage":0,"evidence_usage":0,"rebuttal":0,"clarity":0},
"strengths":["..."],"improvements":["..."],"research_questions":["..."]}.
Scores integers 0-100; do not predict a real case outcome, do not evaluate personal traits.""",
          {"facts":t["facts"],"transcript":[{"role":m["role"],"text":m["text"],"sources":[s["chunk_id"] for s in m["sources"]]} for m in history]})
        scores=value["scores"]
        if any(type(scores.get(k)) is not int or not 0<=scores[k]<=100 for k in METRICS):
            raise ValueError("Invalid scores")
        report={"scores":{k:scores[k] for k in METRICS},"overall":round(sum(scores[k] for k in METRICS)/len(METRICS)),
                "notice":NOTICE}
        for key in ("strengths","improvements","research_questions"):
            if not isinstance(value.get(key),list) or any(not isinstance(x,str) for x in value[key]):
                raise ValueError("Invalid report")
            report[key]=[x[:1000] for x in value[key][:10]]
    except Exception as exc:
        raise HTTPException(502,"Could not produce valid practice report; retry.") from exc
    if t["replay_id"]:
        with db() as con:
            replay=row_or_404(con,"SELECT * FROM replays WHERE id=?",(t["replay_id"],))
            judgment=row_or_404(con,"SELECT id,title,citation,year,source_url FROM documents WHERE id=?",(replay["judgment_id"],))
        report["historical_judgment"]=judgment|{"pdf_url":f"/api/documents/{judgment['id']}/pdf"}
        excerpts=retrieval.document_passages(judgment["id"],12)
        try:
            comparison=model_json("""Compare the user's advocacy with supplied historical judgment excerpts. Return JSON {"comparison":"...","chunk_ids":[1]}.
Only discuss what excerpts actually show; if incomplete say so. No outcome prediction.""",
               {"transcript":[m["text"] for m in history if m["role"]=="user"],"evidence":excerpts})
            refs=validate_ids(comparison.get("chunk_ids"),excerpts)
            if refs and isinstance(comparison.get("comparison"),str):
                report["historical_comparison"]={"text":comparison["comparison"],"sources":refs}
        except Exception:
            report["historical_comparison_status"]="unavailable"
    with db() as con:
        changed=con.execute("UPDATE trials SET status='finished',report=?,version=version+1,memory_status=? WHERE id=? AND version=? AND status='active'",
                            (jdump(report),"pending" if retain_feedback else "not_requested",trial_id,t["version"])).rowcount
        if changed!=1:
            raise HTTPException(409,"Trial changed; reload")
    if retain_feedback:
        status="disabled"
        if memory.enabled():
            try:
                # Retain numerical rubric only, not transcript, case facts or model-produced legal assertions.
                weakest=sorted(report["scores"],key=report["scores"].get)[:2]
                memory.retain(t["domain"],"Advocacy practice rubric (simulated, no legal facts): "+jdump(report["scores"])
                              +". Next-session practice focus: "+", ".join(weakest))
                status="accepted"
            except Exception:
                status="failed"
        with db() as con:
            con.execute("UPDATE trials SET memory_status=? WHERE id=?",(status,trial_id))
    return public_trial(trial(trial_id))
