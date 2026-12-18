from config import DATA_DIR
from database import db

PDF_DIR = DATA_DIR / "pdfs"

with db() as con:
    rows = con.execute("""
        SELECT id, title, filename, domain
        FROM documents
        ORDER BY domain, title
    """)

    found = 0
    missing = 0

    for row in rows:
        pdf_path = PDF_DIR / row["filename"]
        status = "FOUND" if pdf_path.exists() else "MISSING"

        print(f"{row['domain']} | {row['title']} | {status}")

        if status == "FOUND":
            found += 1
        else:
            missing += 1

    print("\nPDF AUDIT SUMMARY")
    print(f"Found: {found}")
    print(f"Missing: {missing}")