from fastapi import APIRouter
from pydantic import BaseModel
from typing import List
from audit_service import append_to_ledger

router = APIRouter(prefix="/api/v1/collusion", tags=["Cartel / Collusion Detection"])

class BidderMetadata(BaseModel):
    bidder_id: str
    company_name: str
    directors: List[str]
    registered_address: str
    document_author_metadata: str

@router.post("/analyze")
def detect_collusion(bidders: List[BidderMetadata]):
    """Looks for suspicious patterns across multiple bids in parallel[cite: 488]."""
    flags = []
    seen_addresses = {}
    seen_directors = {}
    seen_authors = {}

    for bidder in bidders:
        # Check Shared Addresses [cite: 490]
        addr = bidder.registered_address.lower().strip()
        if addr in seen_addresses:
            flags.append(f"Shared Address: {bidder.company_name} and {seen_addresses[addr]}")
        else:
            seen_addresses[addr] = bidder.company_name

        # Check Shared Directors [cite: 489]
        for director in bidder.directors:
            dir_name = director.lower().strip()
            if dir_name in seen_directors:
                flags.append(f"Common Director: '{director}' is on board of {bidder.company_name} & {seen_directors[dir_name]}")
            else:
                seen_directors[dir_name] = bidder.company_name
                
        # Check Document Metadata [cite: 493]
        author = bidder.document_author_metadata.lower().strip()
        if author in seen_authors:
            flags.append(f"Metadata Overlap: identical MS Word 'Author' ({author}) in {bidder.company_name} & {seen_authors[author]}")
        else:
            seen_authors[author] = bidder.company_name

    risk_level = "HIGH" if flags else "LOW"
    append_to_ledger("COLLUSION_SCAN", {"bidders_scanned": len(bidders), "risk": risk_level})
    
    return {"risk_level": risk_level, "flags": flags, "message": "Raises a Collusion Risk Flag for the committee[cite: 497]."}