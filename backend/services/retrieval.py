import re
from database import db

STOP = set("a an the is are was were what how why can could should would i we you me my our it this that of for in on to and or by with from about please find give tell case cases court judgment judgement law legal relevant".split())
BASE = """SELECT c.id AS chunk_id,c.page,c.text,d.id AS document_id,d.title,
                   d.kind,d.court,d.year,d.citation,d.source_url
            FROM chunks c JOIN documents d ON d.id=c.document_id"""

def decorate(rows):
    return [dict(r) | {"pdf_url": f"/api/documents/{r['document_id']}/pdf#page={r['page']}"} for r in rows]

def keyword_search(question, domain, limit=8, *, exclude=(), before_year=None, kind=None):
    tokens = list(dict.fromkeys(t.lower() for t in re.findall(r"\w+", question)
                               if t.lower() not in STOP and len(t) > 1))[:40]
    if not tokens:
        return []
    expression = " OR ".join('"' + t + '"' for t in tokens)
    clauses = ["chunk_search MATCH ?", "d.domain=?"]
    params = [expression,domain]
    if exclude:
        clauses.append("d.id NOT IN (" + ",".join("?" for _ in exclude) + ")")
        params.extend(exclude)
    if before_year is not None:
        clauses.append("d.year IS NOT NULL AND d.year < ?")
        params.append(before_year)
    if kind:
        clauses.append("d.kind=?")
        params.append(kind)
    with db() as con:
        rows = con.execute(BASE + " JOIN chunk_search ON chunk_search.rowid=c.id WHERE "
                           + " AND ".join(clauses) + " ORDER BY bm25(chunk_search),c.id LIMIT ?",
                           params+[limit]).fetchall()
    return decorate(rows)

def by_ids(ids,domain):
    if not ids:
        return []
    with db() as con:
        rows=con.execute(BASE+" WHERE d.domain=? AND c.id IN ("+",".join("?" for _ in ids)+")",
                         [domain,*ids]).fetchall()
    return decorate(rows)

def document_passages(doc_id,limit=20):
    with db() as con:
        rows=con.execute(BASE+" WHERE d.id=? ORDER BY c.page,c.id LIMIT ?",(doc_id,limit)).fetchall()
    return decorate(rows)

def search_passages(question, domain, limit=8, *, exclude=(), before_year=None, kind=None):
    from services import semantic
    options={"exclude":exclude,"before_year":before_year,"kind":kind}
    keyword=keyword_search(question,domain,limit*2 if semantic.enabled() else limit,**options)
    if not semantic.enabled():
        return keyword
    # Rank fusion is deterministic; explicit fallback if optional embedding service is absent.
    try:
        semantic_ids=semantic.rank(question,domain,limit*2,**options)
    except Exception:
        return keyword[:limit]
    scores={}
    for ranking in ([p["chunk_id"] for p in keyword],semantic_ids):
        for rank,chunk_id in enumerate(ranking,1):
            scores[chunk_id]=scores.get(chunk_id,0)+1/(60+rank)
    ids=sorted(scores,key=lambda i:(-scores[i],i))[:limit]
    mapping={p["chunk_id"]:p for p in by_ids(ids,domain)}
    # Enforce filter constraints again, even when using semantic results.
    return [mapping[i] for i in ids if i in mapping and mapping[i]["document_id"] not in exclude
            and (before_year is None or mapping[i]["year"] is not None and mapping[i]["year"]<before_year)
            and (kind is None or mapping[i]["kind"]==kind)]
