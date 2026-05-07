import uuid
import logging
from sqlalchemy.orm import Session
from db_models import SessionLocal, TenderCriterion, BidderEvidence
from tender_extractor import extract_tender_criteria
from bidder_extractor import dual_path_extraction
from semantic_matcher import check_semantic_similarity

# Setup basic logging for the web server
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==========================================
# ENDPOINT 1: REGISTER A NEW TENDER
# ==========================================
def register_tender(tender_id: str, tender_text: str) -> dict:
    """
    Called by the website when an officer uploads a Tender PDF.
    Extracts criteria via LLM and locks them into the Postgres DB.
    """
    session: Session = SessionLocal()
    try:
        logger.info(f"Extracting criteria for Tender: {tender_id}")
        criteria_list = extract_tender_criteria(tender_text, tender_id)
        
        saved_count = 0
        for c in criteria_list:
            db_criterion = TenderCriterion(
                id=f"{tender_id}-{c.criterion_id}", # Ensure globally unique ID
                tender_id=tender_id,
                category=c.category,
                mandatory=c.mandatory,
                metric=c.metric,
                operator=c.operator,
                target_value=c.target_value
            )
            session.merge(db_criterion)
            saved_count += 1
            
        session.commit()
        return {"status": "success", "message": f"Saved {saved_count} criteria to Evidence Graph."}
    
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to register tender: {str(e)}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()

# ==========================================
# ENDPOINT 2: PROCESS BIDDER SUBMISSION
# ==========================================
def process_bidder_submission(tender_id: str, bidder_id: str, document_hash: str, bidder_text: str) -> dict:
    """
    Called by the website when a bidder uploads their final bid PDF.
    Builds the Evidence Graph and runs the Layer 5 Evaluation Logic.
    """
    session: Session = SessionLocal()
    evaluation_results = []
    bidder_passed = True # Assume pass until a mandatory criterion fails
    
    try:
        # 1. Fetch the exact rules for this specific tender
        active_criteria = session.query(TenderCriterion).filter_by(tender_id=tender_id).all()
        
        if not active_criteria:
            return {"status": "error", "message": "Tender ID not found in database."}

        logger.info(f"Evaluating Bidder {bidder_id} against {len(active_criteria)} criteria...")

        # 2. Iterate through rules and build the Evidence Graph
        # Track overall status
        has_fails = False
        has_reviews = False

        # 2. Iterate through rules and build the Evidence Graph
        for criterion in active_criteria:
            extracted_value = None
            confidence = 0.0
            method = "not_found"
            eval_status = "FAIL" # Default to fail unless proven otherwise
            
            # ROUTING LOGIC: Semantic vs Deterministic extraction
            fuzzy_keywords = ["experience", "project", "similar", "nature"]
            is_fuzzy = any(kw in criterion.metric.lower() for kw in fuzzy_keywords) or \
                       any(kw in str(criterion.target_value).lower() for kw in fuzzy_keywords)

            if is_fuzzy or criterion.operator == "semantic_match":
                # Use Vector Embeddings for Fuzzy Matching
                target_desc = str(criterion.target_value)
                score, _ = check_semantic_similarity(target_desc, bidder_text)
                
                extracted_value = {"matched_text": "Semantic analysis executed", "score": score}
                confidence = score
                method = "bge_m3_embedding"
                
                # --- NEW LOGIC: Human-in-the-Loop ---
                if score >= 0.75:
                    eval_status = "PASS"
                elif score >= 0.50: # Between 50% and 74% requires human eyes
                    eval_status = "NEEDS_REVIEW"
                else:
                    eval_status = "FAIL"
                
            else:
                # Use Dual-Path (Regex + LLM) for hard numbers and IDs
                crit_dict = {"metric": criterion.metric}
                val, conf, ext_method = dual_path_extraction(bidder_text, crit_dict)
                
                if val is not None:
                    extracted_value = {"value": val}
                    confidence = conf
                    method = ext_method
                    
                    # Layer 5 Math Evaluation
                    if criterion.operator == ">=" and isinstance(val, (int, float)):
                        eval_status = "PASS" if val >= float(criterion.target_value) else "FAIL"
                    elif criterion.operator == "==":
                        eval_status = "PASS" if str(val).strip().lower() == str(criterion.target_value).strip().lower() else "FAIL"
                    else:
                        eval_status = "PASS"
            
            # 3. Save the Evidence Node to PostgreSQL
            evidence_id = f"E-{str(uuid.uuid4())[:8]}"
            evidence = BidderEvidence(
                id=evidence_id,
                bidder_id=bidder_id,
                criterion_id=criterion.id,
                document_hash=document_hash,
                extracted_value=extracted_value or {"value": "NOT FOUND"},
                extraction_method=method,
                confidence=confidence
            )
            session.add(evidence)
            
            # 4. Update the Bidder's overall status based on mandatory criteria
            if criterion.mandatory:
                if eval_status == "FAIL":
                    has_fails = True
                elif eval_status == "NEEDS_REVIEW":
                    has_reviews = True
                
            evaluation_results.append({
                "metric": criterion.metric,
                "required": criterion.target_value,
                "found": extracted_value,
                "confidence": round(confidence * 100, 2) if method == "bge_m3_embedding" else confidence,
                "status": eval_status
            })

        # Calculate Overall Verdict
        if has_fails:
            overall_verdict = "DISQUALIFIED"
        elif has_reviews:
            overall_verdict = "MANUAL_REVIEW_REQUIRED"
        else:
            overall_verdict = "QUALIFIED"

        session.commit()
        
        return {
            "status": "success",
            "bidder_id": bidder_id,
            "overall_verdict": overall_verdict,
            "evidence_graph": evaluation_results
        }

      
        
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to process bidder: {str(e)}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()
# ==========================================
# LOCAL MOCK TEST (No Frontend Required)
# ==========================================
if __name__ == "__main__":
    import json
    
    print("--- STARTING END-TO-END SYSTEM TEST ---\n")
    
    # 1. Fake Tender Data (Simulating Person 1's OCR of the NIT)
    test_tender_id = "CRPF-2026-MOCK-01"
    test_tender_text = """
    1. The bidder must possess a valid GST registration.
    2. The bidder must have an annual_turnover >= 50000000.
    3. Mandatory: completed projects of similar nature (e.g., Installation of CCTV Systems).
    """
    
    # 2. Fake Bidder Data (Simulating Person 1's OCR of the Bidder's 50-page PDF)
    test_bidder_id = "BIDDER_OMEGA_99"
    test_doc_hash = "abc123sha256fakehash"
    test_bidder_text = """
    We are Bidder Omega. Our GST number is 27AAAAA0000A1Z5.
    According to our audited balance sheet, our turnover was Rs 12.5 Crores.
    Past Experience: We successfully installed IP security cameras and DVR arrays at the Delhi border.
    """
    
    # 3. Fire the Tender Function
    print(">> 1. RUNNING: register_tender()")
    tender_result = register_tender(test_tender_id, test_tender_text)
    print("   Result:", tender_result)
    
    # 4. Fire the Bidder Function
    print("\n>> 2. RUNNING: process_bidder_submission()")
    bidder_result = process_bidder_submission(test_tender_id, test_bidder_id, test_doc_hash, test_bidder_text)
    
    # Print the final JSON payload that the website will use to render the dashboard
    print("\n--- FINAL WEBSITE DASHBOARD PAYLOAD ---")
    print(json.dumps(bidder_result, indent=2))