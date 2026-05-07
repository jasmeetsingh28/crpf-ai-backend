from fastapi import APIRouter
from datetime import datetime
import hashlib
import json

router = APIRouter(prefix="/api/v1/audit", tags=["Cryptographic Audit Trail"])

# In-memory database for the sandbox
AUDIT_LEDGER = []

def append_to_ledger(action: str, payload: dict, user: str = "system") -> str:
    """Helper function to append actions to the hash-chain."""
    prev_hash = AUDIT_LEDGER[-1]["current_hash"] if AUDIT_LEDGER else "0" * 64
    
    record = {
        "timestamp": datetime.now().isoformat(),
        "user": user,
        "action": action,
        "payload": payload,
        "prev_hash": prev_hash
    }
    
    record_string = json.dumps(record, sort_keys=True).encode('utf-8')
    current_hash = hashlib.sha256(record_string).hexdigest()
    
    record["current_hash"] = current_hash
    AUDIT_LEDGER.append(record)
    return current_hash

@router.get("/ledger")
def get_ledger():
    return {"ledger_count": len(AUDIT_LEDGER), "ledger": AUDIT_LEDGER}