"""Usage: python -m scripts.import_pdf path.pdf --title 'Case title' --domain criminal"""
import argparse
from pathlib import Path
from database import init_db
from services.ingestion import ingest_pdf

def main():
    p = argparse.ArgumentParser()
    p.add_argument("pdf", type=Path)
    p.add_argument("--title", required=True)
    p.add_argument("--domain", choices=["criminal","family"],required=True)
    p.add_argument("--kind", choices=["judgment","statute"],default="judgment")
    p.add_argument("--court")
    p.add_argument("--year",type=int)
    p.add_argument("--citation")
    p.add_argument("--source-url")
    args = p.parse_args()
    init_db()
    print(ingest_pdf(args.pdf.read_bytes(),args.title,args.domain,args.kind,
                     args.court,args.year,args.citation,args.source_url))

if __name__ == "__main__":
    main()
