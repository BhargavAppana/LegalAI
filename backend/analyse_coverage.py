
from database import db
from collections import defaultdict

topics = {
    "Substantive criminal law": [
        "murder", "culpable homicide", "intention",
        "common intention", "grievous hurt", "provocation"
    ],
    "Arrest and constitutional safeguards": [
        "grounds of arrest", "arrest", "illegal detention",
        "custody", "remand", "article 21"
    ],
    "Bail": [
        "regular bail", "anticipatory bail", "default bail",
        "cancellation of bail", "bail"
    ],
    "Investigation and police accountability": [
        "investigation", "investigating officer",
        "fair investigation", "police misconduct",
        "investigation lapses"
    ],
    "Evidence and admissibility": [
        "dying declaration", "confession", "admissibility",
        "circumstantial evidence", "evidence act"
    ],
    "Trial and procedural safeguards": [
        "fair trial", "discharge", "charge sheet",
        "cross-examination", "quashing", "prosecution witness"
    ],
    "Conviction and acquittal": [
        "conviction", "acquittal", "benefit of doubt"
    ],
    "Sentencing and punishment": [
        "sentencing", "death penalty", "capital punishment",
        "life imprisonment", "proportionality of sentence"
    ],
    "Remission and premature release": [
        "remission", "premature release", "commutation"
    ],
    "Special criminal statutes": [
        "ndps act", "pocso", "pmla",
        "prevention of corruption act", "sc/st act"
    ]
}

with db() as con:
    documents = con.execute("""
        SELECT id, title
        FROM documents
        WHERE domain = 'criminal'
        ORDER BY title
    """).fetchall()

    print("CRIMINAL JUDGMENTS:", len(documents))

    for doc in documents:
        chunks = con.execute("""
            SELECT text
            FROM chunks
            WHERE document_id = ?
        """, (doc["id"],)).fetchall()

        full_text = "\n".join(
            row["text"] for row in chunks
        ).lower()

        print("\n" + "=" * 75)
        print(doc["title"])

        for topic, keywords in topics.items():
            hits = sum(
                1 for chunk in chunks
                if any(word in chunk["text"].lower()
                       for word in keywords)
            )

            if hits:
                print(f"  {topic}: {hits} matching chunks")
