from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
from audit_service import append_to_ledger  # Import the audit function!

router = APIRouter(prefix="/api/v1/temporal", tags=["Temporal Validity"])

class DateCheckRequest(BaseModel):
    document_name: str
    expiry_date: str 
    tender_opening_date: str 

@router.post("/evaluate")
def check_temporal_validity(req: DateCheckRequest):
    try:
        exp_dt = datetime.strptime(req.expiry_date, "%Y-%m-%d")
        open_dt = datetime.strptime(req.tender_opening_date, "%Y-%m-%d")
        is_valid = exp_dt >= open_dt 
        
        append_to_ledger("TEMPORAL_CHECK", {"doc": req.document_name, "valid": is_valid})
        
        return {
            "document": req.document_name,
            "is_valid": is_valid,
            "message": "Valid" if is_valid else f"Expired before tender opening date."
        }
    except ValueError:
        raise HTTPException(status_code=400, detail="Dates must be YYYY-MM-DD.")