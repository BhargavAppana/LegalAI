
import pandas as pd
import re
import html

df = pd.read_parquet("metadata_2023.parquet")


topics = {
    "BNS 2023 - SUBSTANTIVE OFFENCES": [
        "Bharatiya Nyaya Sanhita",
        "BNS 2023",
        "section 103 BNS",
        "section 64 BNS",
        "section 69 BNS",
        "organised crime",
        "terrorist act",
        "criminal breach of trust",
        "cheating",
        "culpable homicide"
    ],

    "BNSS 2023 - CRIMINAL PROCEDURE": [
        "Bharatiya Nagarik Suraksha Sanhita",
        "BNSS 2023",
        "section 47 BNSS",
        "grounds of arrest",
        "default bail",
        "anticipatory bail",
        "police custody",
        "judicial custody",
        "remand",
        "chargesheet",
        "further investigation",
        "trial in absentia"
    ],

    "BSA 2023 - EVIDENCE": [
        "Bharatiya Sakshya Adhiniyam",
        "BSA 2023",
        "electronic evidence",
        "electronic record",
        "digital evidence",
        "certificate under section 65B",
        "section 63 BSA",
        "expert evidence",
        "dying declaration",
        "confession",
        "burden of proof",
        "presumption of innocence"
    ],

    "BAIL": [
        "anticipatory bail", "regular bail",
        "grant of bail", "cancellation of bail",
        "default bail", "bail conditions"
    ],

    "ARREST AND INVESTIGATION": [
        "arrest", "remand", "investigation",
        "chargesheet", "custodial interrogation"
    ],

    "EVIDENCE": [
        "evidence", "witness", "confession",
        "test identification parade",
        "electronic evidence", "circumstantial evidence"
    ],

    "TRIAL AND PROCEDURE": [
        "discharge", "quashing of FIR",
        "framing of charge", "fair trial",
        "criminal appeal"
    ],

    "SENTENCING": [
        "death penalty", "life imprisonment",
        "sentencing", "remission",
        "premature release"
    ]
}

for topic, keywords in topics.items():
    print("\n" + "=" * 75)
    print(topic)
    print("=" * 75)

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
            print("Headnote:", headnote[:350])

            count += 1

        if count >= 12:
            break

    print("\nCandidates displayed:", count)
