
from database import db

with db() as con:
    print("\n--- CHUNKS TABLE ---")
    for row in con.execute("PRAGMA table_info(chunks)"):
        print(tuple(row))

    print("\n--- FULL TEXT SEARCH TABLE ---")
    for row in con.execute("PRAGMA table_info(chunk_search)"):
        print(tuple(row))

    print("\n--- INDEXED CRIMINAL JUDGMENTS ---")
    rows = con.execute("""
        SELECT d.title, COUNT(c.id) AS chunks
        FROM documents d
        LEFT JOIN chunks c ON c.document_id = d.id
        WHERE d.domain = 'criminal'
        GROUP BY d.id
        ORDER BY d.title
    """).fetchall()

    for row in rows:
        print(f"{row['title']} | {row['chunks']} chunks")
