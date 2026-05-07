from fastapi import APIRouter
from pydantic import BaseModel
from audit_service import append_to_ledger

router = APIRouter(prefix="/api/v1/ambiguity", tags=["Ambiguity Flagging"])

class TenderClause(BaseModel):
    clause_id: str
    text: str

@router.post("/analyze")
def flag_ambiguity(clause: TenderClause):
    fuzzy_keywords = ["similar nature", "approximate", "reputed", "preferred"]
    clause_lower = clause.text.lower()
    
    detected = [kw for kw in fuzzy_keywords if kw in clause_lower]
    append_to_ledger("AMBIGUITY_CHECK", {"clause": clause.clause_id, "flagged": len(detected) > 0})
    
    if detected:
        return {
            "clause_id": clause.clause_id,
            "is_ambiguous": True,
            "message": f"Flags ambiguous tender criteria: {', '.join(detected)}."
        }
    return {"clause_id": clause.clause_id, "is_ambiguous": False, "message": "Clear."}