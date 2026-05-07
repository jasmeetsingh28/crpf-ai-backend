from fastapi import APIRouter
from audit_service import append_to_ledger

router = APIRouter(prefix="/api/v1/verify", tags=["Live API Verification"])

# Mock databases for the sandbox
VALID_GSTNS = ["22AAAAA0000A1Z5", "07AABCB1234C1Z2"]
VALID_UDINS = ["241234567890123456"]

@router.get("/gstn/{gstn_number}")
def verify_gstn(gstn_number: str):
    """Simulates checking if a GST number is currently active[cite: 461, 463]."""
    is_valid = gstn_number in VALID_GSTNS
    append_to_ledger("API_VERIFY_GSTN", {"gstn": gstn_number, "valid": is_valid})
    
    if is_valid:
        return {"status": "PASSED", "message": "GSTIN active status verified at GSTN API."}
    return {"status": "FAILED", "message": "GSTIN invalid or inactive."}

@router.get("/udin/{udin_number}")
def verify_udin(udin_number: str):
    """Simulates verifying a CA certificate at ICAI[cite: 468, 469]."""
    is_valid = udin_number in VALID_UDINS
    append_to_ledger("API_VERIFY_UDIN", {"udin": udin_number, "valid": is_valid})
    
    if is_valid:
        return {"status": "PASSED", "message": "UDIN verified at ICAI mock server."}
    return {"status": "FAILED", "message": "Invalid UDIN. Potential forged CA certificate[cite: 469]."}