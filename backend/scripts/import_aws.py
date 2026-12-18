"""Import metadata for one year; optionally download selected PDFs after manual classification.
Requires pip install -r requirements-data.txt. Public S3 access, no AWS credentials.
"""
import argparse
import hashlib
import tempfile
import re
from pathlib import Path
from urllib.parse import quote
from database import db, init_v2
from services.ingestion import ingest_pdf, MAX_PDF_SIZE

BUCKET="indian-supreme-court-judgments"

def key_for(path, year):
    raw = str(path).strip()

    if not raw or raw in {"nan", "None", "<NA>"}:
        return None

    prefix = f"data/pdf/year={year}/english/"
    raw = raw.removeprefix(f"s3://{BUCKET}/").removeprefix("/")

    # Metadata contains identifiers such as 2023_15_808_820.
    if re.fullmatch(r"\d{4}_\d+_\d+_\d+", raw):
        if not raw.startswith(f"{year}_"):
            return None
        return prefix + raw + "_EN.pdf"

    # Also support already complete PDF filenames.
    filename = raw.rsplit("/", 1)[-1]
    if not re.fullmatch(r"[^/\\]+\.pdf", filename, re.I):
        return None

    return prefix + filename
def main():
    import boto3
    from botocore import UNSIGNED
    from botocore.config import Config
    import pandas as pd
    p=argparse.ArgumentParser()
    p.add_argument("--year",type=int,required=True)
    p.add_argument("--index-id",action="append",default=[],help="Catalogue ID of a manually selected case; repeat as needed.")
    p.add_argument("--domain",choices=["criminal","family"])
    args=p.parse_args()
    if args.index_id and not args.domain:
        p.error("--index-id requires --domain")
    s3=boto3.client("s3",region_name="ap-south-1",config=Config(signature_version=UNSIGNED))
    init_v2()
    with tempfile.TemporaryDirectory() as temp:
        local=Path(temp)/"metadata.parquet"
        s3.download_file(BUCKET,f"metadata/parquet/year={args.year}/metadata.parquet",str(local))
        frame=pd.read_parquet(local)
    if "path" not in frame or "title" not in frame:
        raise ValueError("Dataset schema changed: expected path and title")
    def val(row,name):
        value=row.get(name)
        return str(value) if value is not None and str(value) not in {"nan","None","<NA>"} else None
    rows=[]
    for _,r in frame.iterrows():
        key=key_for(val(r,"path"),args.year)
        title=val(r,"title")
        if key and title:
            ident=hashlib.sha256(key.encode()).hexdigest()[:24]
            rows.append((ident,title,args.year,val(r,"court") or "Supreme Court of India",val(r,"citation"),key,
                         f"https://{BUCKET}.s3.amazonaws.com/{quote(key,safe='/=')}"))
    with db() as con:
        con.executemany("INSERT OR IGNORE INTO catalogue(id,title,year,court,citation,pdf_key,source_url) VALUES (?,?,?,?,?,?,?)",rows)
    print(f"Imported {len(rows)} metadata rows (catalogue only, not legal evidence).")
    for ident in args.index_id:
        with db() as con:
            row=con.execute("SELECT * FROM catalogue WHERE id=? AND year=?",(ident,args.year)).fetchone()
        if not row:
            raise ValueError(f"Unknown catalogue ID: {ident}")
        obj=s3.get_object(Bucket=BUCKET,Key=row["pdf_key"])
        try:
            data=obj["Body"].read(MAX_PDF_SIZE+1)
        finally:
            obj["Body"].close()
        print(ingest_pdf(data,row["title"],args.domain,"judgment",row["court"],row["year"],row["citation"],row["source_url"]))

if __name__=="__main__":
    main()
