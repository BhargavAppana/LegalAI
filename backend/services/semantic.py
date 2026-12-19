import os
from functools import lru_cache
from database import db

@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(os.getenv("EMBEDDING_MODEL","sentence-transformers/all-MiniLM-L6-v2"))

def model_name():
    return os.getenv("EMBEDDING_MODEL","sentence-transformers/all-MiniLM-L6-v2")

def enabled():
    return os.getenv("SEMANTIC_ENABLED","false").lower()=="true"

def ensure_table():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS chunk_embeddings(
            chunk_id INTEGER REFERENCES chunks(id), model TEXT, vector BLOB NOT NULL,
            PRIMARY KEY(chunk_id,model))""")

def build(batch_size=64):
    import numpy as np
    ensure_table()
    count=0
    while True:
        with db() as con:
            rows=con.execute("""SELECT id,text FROM chunks c WHERE NOT EXISTS
                (SELECT 1 FROM chunk_embeddings e WHERE e.chunk_id=c.id AND e.model=?)
                 ORDER BY id LIMIT ?""",(model_name(),batch_size)).fetchall()
        if not rows:
            break
        vectors=model().encode([r["text"] for r in rows],normalize_embeddings=True)
        with db() as con:
            con.executemany("INSERT OR REPLACE INTO chunk_embeddings VALUES (?,?,?)",
                            [(r["id"],model_name(),np.asarray(v,dtype="<f4").tobytes()) for r,v in zip(rows,vectors)])
        count+=len(rows)
    return count

def rank(question,domain,limit,exclude=(),before_year=None,kind=None):
    import numpy as np
    ensure_table()
    sql="""SELECT e.chunk_id,e.vector FROM chunk_embeddings e JOIN chunks c ON c.id=e.chunk_id
           JOIN documents d ON d.id=c.document_id WHERE e.model=? AND d.domain=?"""
    args=[model_name(),domain]
    if exclude:
        sql+=" AND d.id NOT IN ("+",".join("?" for _ in exclude)+")"
        args.extend(exclude)
    if before_year is not None:
        sql+=" AND d.year IS NOT NULL AND d.year<?"
        args.append(before_year)
    if kind:
        sql+=" AND d.kind=?"
        args.append(kind)
    with db() as con:
        rows=con.execute(sql,args).fetchall()
    if not rows:
        return []
    query=np.asarray(model().encode(question,normalize_embeddings=True),dtype=np.float32)
    scored=[]
    for row in rows:
        vector=np.frombuffer(row["vector"],dtype="<f4")
        if vector.shape==query.shape:
            scored.append((float(vector @ query),row["chunk_id"]))
    return [i for score,i in sorted(scored,reverse=True)[:limit] if score>0.15]
