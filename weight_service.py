from fastapi import APIRouter
from pydantic import BaseModel
from typing import List
from audit_service import append_to_ledger

router = APIRouter(prefix="/api/v1/weights", tags=["Evidence Weight Model"])

class EvidenceItem(BaseModel):
    evidence_type: str
    weight: float

class WeightCheckRequest(BaseModel):
    criterion_id: str
    evidence_submitted: List[EvidenceItem]
    threshold: float = 1.0

@router.post("/evaluate")
def check_evidence_weights(req: WeightCheckRequest):
    total_weight = sum(item.weight for item in req.evidence_submitted)
    passed = total_weight >= req.threshold
    
    append_to_ledger("WEIGHT_CHECK", {"criterion": req.criterion_id, "passed": passed})
    
    return {
        "criterion_id": req.criterion_id,
        "total_weight_achieved": total_weight,
        "threshold_required": req.threshold,
        "status": "PASS" if passed else "FAIL"
    }