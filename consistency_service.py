from fastapi import APIRouter
from pydantic import BaseModel
from audit_service import append_to_ledger

router = APIRouter(prefix="/api/v1/consistency", tags=["Cross-Criterion Consistency"])

class ConsistencyRequest(BaseModel):
    bidder_id: str
    value_a_source: str
    value_a: float
    value_b_source: str
    value_b: float
    tolerance: float = 0.0

@router.post("/evaluate")
def check_consistency(req: ConsistencyRequest):
    difference = abs(req.value_a - req.value_b)
    is_consistent = difference <= req.tolerance
    
    append_to_ledger("CONSISTENCY_CHECK", {"bidder": req.bidder_id, "consistent": is_consistent})
    
    if not is_consistent:
        return {"status": "INCONSISTENT", "message": f"Mismatch caught: {req.value_a} vs {req.value_b}"}
    return {"status": "CONSISTENT", "message": "Values align."}