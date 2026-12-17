import re
from database import db

STOP = set("a an the is are was were what how why can could should would i we you me my our it this that of for in on to and or by with from about please find give tell case cases court judgment judgement law legal relevant".split())

def search_passages(question, domain, limit=8):
    tokens = list(dict.fromkeys(t.lower() for t in re.findall(r"[\w]+", question)
                               if t.lower() not in STOP and len(t) > 1))[:30]
    if not tokens:
        return []
    # FTS expressions are built only from word tokens, with SQL parameters.
    expression = " OR ".join('"' + t.replace('"', '""') + '"' for t in tokens)
    with db() as con:
        rows = con.execute("""
            SELECT c.id AS chunk_id,c.page,c.text,d.id AS document_id,d.title,
                   d.kind,d.court,d.year,d.citation,d.source_url
            FROM chunk_search
            JOIN chunks c ON c.id=chunk_search.rowid
            JOIN documents d ON d.id=c.document_id
            WHERE chunk_search MATCH ? AND d.domain=?
            ORDER BY bm25(chunk_search) LIMIT ?
        """, (expression, domain, limit)).fetchall()
    return [dict(r) | {"pdf_url": f"/api/documents/{r['document_id']}/pdf#page={r['page']}"} for r in rows]
