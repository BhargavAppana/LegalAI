import hashlib
import uuid
import sqlite3
import fitz
from config import DATA_DIR
from database import db

MAX_PDF_SIZE = 20 * 1024 * 1024

def split_page(text):
    # Keep citation page numbers accurate. Overlap preserves adjacent context.
    words = text.split()
    return [" ".join(words[i:i+240]) for i in range(0, len(words), 200)
            if len(words[i:i+240]) >= 12]

def ingest_pdf(data, title, domain, kind, court=None, year=None, citation=None, source_url=None):
    if domain not in {"criminal","family"} or kind not in {"judgment","statute"}:
        raise ValueError("Invalid domain or document kind")
    if len(data) > MAX_PDF_SIZE or not data.startswith(b"%PDF-"):
        raise ValueError("Upload a valid PDF under 20 MB.")
    digest = hashlib.sha256(data).hexdigest()
    with db() as con:
        existing = con.execute("SELECT id FROM documents WHERE content_hash=? AND domain=?",
                               (digest, domain)).fetchone()
        if existing:
            return {"document_id": existing["id"], "status": "already_indexed"}
    passages = []
    try:
        with fitz.open(stream=data, filetype="pdf") as pdf:
            if len(pdf) > 500:
                raise ValueError("PDF exceeds 500 pages.")
            for i, page in enumerate(pdf, start=1):
                for chunk in split_page(page.get_text(sort=True)):
                    passages.append((i, chunk))
    except (fitz.FileDataError, RuntimeError) as e:
        raise ValueError("Could not read PDF; check whether it is damaged or protected.") from e
    if not passages:
        raise ValueError("No searchable text. Scanned PDFs need OCR before uploading.")
    doc_id = uuid.uuid4().hex
    dest = DATA_DIR / "pdfs" / (doc_id + ".pdf")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    try:
        with db() as con:
            con.execute("""INSERT INTO documents
                (id,title,domain,kind,court,year,citation,source_url,filename,content_hash)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (doc_id,title,domain,kind,court,year,citation,source_url,dest.name,digest))
            con.executemany("INSERT INTO chunks(document_id,page,text) VALUES (?,?,?)",
                            [(doc_id,p,t) for p,t in passages])
    except sqlite3.IntegrityError:
        dest.unlink(missing_ok=True)
        with db() as con:
            existing=con.execute("SELECT id FROM documents WHERE content_hash=? AND domain=?",(digest,domain)).fetchone()
        if existing:
            return {"document_id":existing["id"],"status":"already_indexed"}
        raise
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    return {"document_id": doc_id, "status": "indexed", "chunks": len(passages)}
