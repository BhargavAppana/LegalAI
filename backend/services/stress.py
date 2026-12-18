import uuid
from database import db
from fastapi import HTTPException
from services import retrieval
from services.common import workspace, model_json, validate_ids, jdump

def run(workspace_id,argument):
    ws=workspace(workspace_id)
    evidence=retrieval.search_passages(argument+" "+ws["facts"][:1200],ws["domain"],limit=12)
    try:
        value=model_json("""Adversarially stress-test the supplied legal argument. Identify unsupported assumptions,
missing evidence and contrary interpretations. Return JSON {"claims":[{"claim":"...","assessment":"supported|weak|unsupported","challenge":"...","chunk_ids":[]}],
"research_questions":["..."]}. Label supported only if supplied evidence backs it. No outcome prediction, never invent citations.
""",{"argument":argument,"facts":ws["facts"],"evidence":evidence})
        if not isinstance(value["claims"],list) or not isinstance(value["research_questions"],list):
            raise ValueError("Invalid report")
        nodes=[]
        edges=[]
        for i,claim in enumerate(value["claims"][:20]):
            if not isinstance(claim,dict) or not all(isinstance(claim.get(k),str) for k in ("claim","challenge","assessment")):
                continue
            refs=validate_ids(claim.get("chunk_ids",[]),evidence)
            assessment=claim["assessment"]
            if refs is None or not refs:
                assessment="unsupported"
                refs=[]
            elif assessment not in ("supported","weak","unsupported"):
                assessment="weak"
            cid=f"claim-{i}"
            nodes.append({"id":cid,"type":"claim","text":claim["claim"],"assessment":assessment,"challenge":claim["challenge"]})
            for src in refs:
                sid=f"source-{src['chunk_id']}"
                if not any(n["id"]==sid for n in nodes):
                    nodes.append({"id":sid,"type":"source","source":src})
                edges.append({"from":cid,"to":sid,"relationship":"cited_evidence"})
        report={"nodes":nodes,"edges":edges,"research_questions":[q[:1000] for q in value["research_questions"] if isinstance(q,str)][:15],
                "notice":"AI assessments are provisional. Valid source IDs do not prove legal support."}
    except Exception as exc:
        raise HTTPException(502,"Stress-test model returned an invalid response") from exc
    ident=uuid.uuid4().hex
    with db() as con:
        con.execute("INSERT INTO stress_reports(id,workspace_id,report) VALUES (?,?,?)",(ident,workspace_id,jdump(report)))
    return {"id":ident,**report}
