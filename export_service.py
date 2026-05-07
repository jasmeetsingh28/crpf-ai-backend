from fastapi import APIRouter
from pydantic import BaseModel
from typing import Any, Dict
from audit_service import append_to_ledger

router = APIRouter(prefix="/api/v1/export", tags=["RTI-Ready Export"])

class FullEvaluationReport(BaseModel):
    bidder_id: str
    verdicts: Dict[str, str]
    commercial_data: Dict[str, Any]  # Stuff that shouldn't be public
    internal_scratch_work: str       # Internal AI reasoning

@router.post("/rti-redact")
def generate_rti_export(report: FullEvaluationReport):
    """One-button generation of an RTI-disclosable report[cite: 519]."""
    
    # Create a new dictionary omitting the sensitive fields
    rti_safe_report = {
        "bidder_id": report.bidder_id,
        "verdicts": report.verdicts,
        "redaction_notice": "Commercial data and internal scratch-work have been redacted under RTI guidelines[cite: 519]."
    }
    
    append_to_ledger("RTI_EXPORT_GENERATED", {"bidder": report.bidder_id})
    
    return rti_safe_report