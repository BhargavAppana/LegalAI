
import pandas as pd
import re
import html

df = pd.read_parquet("metadata_2023.parquet")

topics = {
    "CHILD CUSTODY": [
        "child custody", "custody", "minor child",
        "guardian", "guardianship", "visitation",
        "parental rights", "family court"
    ],

    "DOMESTIC VIOLENCE": [
        "section 12", "section 17", "section 18",
        "section 19", "section 20", "section 21",
        "section 22", "protection of women",
        "498a", "section 125 crpc"
    ]
}

for topic, keywords in topics.items():

    print("\n" + "=" * 70)
    print(topic)
    print("=" * 70)

    count = 0

    for _, row in df.iterrows():

        raw = str(row["raw_html"])

        match = re.search(
            r"HEADNOTES(.*?)(?:<strong class=['\"]caseDetailsTD|$)",
            raw,
            re.IGNORECASE | re.DOTALL
        )

        if not match:
            continue

        headnote = html.unescape(
            re.sub(r"<[^>]+>", " ", match.group(1))
        )

        headnote = re.sub(r"\s+", " ", headnote).strip()

        matched = [
            word for word in keywords
            if word in headnote.lower()
        ]

        if matched:
            print("\nTitle:", row["title"])
            print("Citation:", row["citation"])
            print("Path:", row["path"])
            print("Matched:", ", ".join(matched))
            print("Headnote:", headnote[:500])

            count += 1

        if count >= 30:
            break

    print("\nCandidates displayed:", count)
