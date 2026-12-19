import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import db

candidates = [
    "PRIYA INDORIA",
    "PANKAJ BANSAL",
    "RAM KISHOR ARORA",
    "MUNNA PANDEY",
    "IRFAN @ NAKA",
]

with db() as con:
    for name in candidates:
        print(f"\n{'=' * 60}")
        print(name)

        rows = con.execute("""
            SELECT id, title, year, citation, pdf_key
            FROM catalogue
            WHERE UPPER(title) LIKE ?
            ORDER BY year DESC
        """, (f"%{name}%",)).fetchall()

        for row in rows:
            print(dict(row))
