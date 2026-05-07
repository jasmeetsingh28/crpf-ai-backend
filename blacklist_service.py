from fastapi import APIRouter
from audit_service import append_to_ledger

router = APIRouter(prefix="/api/v1/blacklist", tags=["Debarred Vendor Screening"])

# Mock Blacklist Database
BLACKLISTED_PANS = ["ABCDE1234F", "VWXYZ9876Q"]

@router.get("/check/{pan_number}")
def check_blacklist(pan_number: str):
    """Automatic check against the CVC / CRPF debarred list[cite: 472]."""
    is_blacklisted = pan_number.upper() in BLACKLISTED_PANS
    append_to_ledger("BLACKLIST_CHECK", {"pan": pan_number, "blacklisted": is_blacklisted})
    
    if is_blacklisted:
        return {
            "pan": pan_number,
            "status": "FLAGGED",
            "message": "CRITICAL: Bidder PAN found on the debarred/blacklist[cite: 473]."
        }
    return {"pan": pan_number, "status": "CLEAR", "message": "Vendor is clear."}