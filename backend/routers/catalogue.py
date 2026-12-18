from fastapi import APIRouter,Query
from database import db
router=APIRouter(prefix="/api/catalogue",tags=["Legal Catalogue"])

@router.get("")
def catalogue(q:str=Query("",max_length=300),year:int|None=None,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    clauses=["(title LIKE ? OR citation LIKE ?)"]; args=[f"%{q}%",f"%{q}%"]
    if year:
        clauses.append("year=?");args.append(year)
    with db() as con:
        return [dict(r)|{"catalogue_only":True} for r in con.execute("SELECT * FROM catalogue WHERE "+" AND ".join(clauses)+" ORDER BY year DESC,id LIMIT ? OFFSET ?",args+[limit,offset])]
