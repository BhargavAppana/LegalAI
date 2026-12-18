
from database import db

PHRASES = [
    "question for consideration",
    "questions for consideration",
    "issue before us",
    "we hold",
    "it is held",
    "we are of the opinion",
    "in view of the above",
    "for the reasons stated",
    "the conclusion",
    "the question is",
    "we accordingly",
]

with db() as con:
    judgments = con.execute("""
        SELECT id, title
        FROM documents
        WHERE domain = 'criminal'
        ORDER BY title
        LIMIT 5 OFFSET 20
    """).fetchall()

    output = []

    for judgment in judgments:
        output.append("=" * 90)
        output.append("JUDGMENT: " + judgment["title"])
        output.append("ID: " + judgment["id"])
        output.append("=" * 90)

        chunks = con.execute("""
            SELECT page, text
            FROM chunks
            WHERE document_id = ?
            ORDER BY page, id
        """, (judgment["id"],)).fetchall()

        if not chunks:
            output.append("No text chunks found.")
            continue

        output.append("\n--- OPENING PORTION ---")

        for chunk in chunks[:2]:
            output.append(
                f"\nPage {chunk['page']}:\n{chunk['text'][:1800]}"
            )

        output.append("\n--- POSSIBLE ISSUES AND HOLDINGS ---")

        found = 0

        for chunk in chunks:
            content = chunk["text"]
            lower_content = content.lower()

            for phrase in PHRASES:
                position = lower_content.find(phrase)

                if position != -1:
                    start = max(0, position - 350)
                    end = min(len(content), position + 900)

                    output.append(
                        f"\nPage {chunk['page']} | Phrase: {phrase}\n"
                    )
                    output.append(content[start:end])
                    found += 1
                    break

            if found >= 4:
                break

        if found == 0:
            output.append("No matching phrases found.")

        output.append("\n")

file_name = "judgment_inspection.txt"

with open(file_name, "w", encoding="utf-8") as file:
    file.write("\n".join(output))

print("Inspection completed.")
print("Judgments inspected:", len(judgments))
print("Output saved to:", file_name)

