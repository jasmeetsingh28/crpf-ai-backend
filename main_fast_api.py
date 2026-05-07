import uuid
import logging
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

# Import your custom modules
from db_models import SessionLocal, TenderCriterion, BidderEvidence
from tender_extractor import extract_tender_criteria
from bidder_extractor import dual_path_extraction
from semantic_matcher import check_semantic_similarity

# Setup Web Server Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(title="CRPF Procurement AI Engine", version="1.0")

# ==========================================
# INPUT DATA MODELS (Pydantic)
# ==========================================
class Thresholds(BaseModel):
    pass_score: float = 0.75
    review_score: float = 0.50

class UnifiedEvaluationPayload(BaseModel):
    tender_id: str
    tender_text: str
    bidder_id: str
    bidder_text: str
    officer_id: str
    upload_timestamp: str
    thresholds: Thresholds = Thresholds()

# ==========================================
# HELPER: HUMAN-READABLE EVIDENCE GENERATOR
# ==========================================
def generate_evidence_reason(metric: str, required: any, found: any, verdict: str, method: str, score: float) -> str:
    """Translates raw AI data into a 1-2 sentence human-readable justification."""
    if verdict == "FAIL" and found is None:
        return f"The AI could not locate any text matching the '{metric}' requirement in the submission."
        
    if method == "bge_m3_embedding":
        if verdict == "PASS":
            return f"The bidder's document contained text that strongly matches '{required}' with a {score}% semantic confidence."
        elif verdict == "NEEDS_REVIEW":
            return f"The AI found a partial match for '{required}' (Score: {score}%). A human officer must review the text to confirm full compliance."
        else:
            return f"The highest semantic match score ({score}%) was too low to satisfy the '{required}' requirement."
            
    else:
        found_val = found.get("value", "Unknown")
        if verdict == "PASS":
            return f"The extracted value '{found_val}' successfully meets or exceeds the tender requirement of '{required}'."
        else:
            return f"The extracted value '{found_val}' fails to meet the tender requirement of '{required}'."

# ==========================================
# ENDPOINT: PROCESS FULL PIPELINE
# ==========================================
@app.post("/api/v1/process_evaluation")
def process_evaluation(payload: UnifiedEvaluationPayload):
    """
    Accepts the unified JSON payload, extracts rules, evaluates the bidder, 
    saves the audit trail to Postgres, and returns the dashboard JSON.
    """
    session: Session = SessionLocal()
    evaluation_results = []
    
    try:
        # STEP 1: EXTRACT & SAVE TENDER RULES
        logger.info(f"Extracting criteria for Tender: {payload.tender_id}")
        criteria_list = extract_tender_criteria(payload.tender_text, payload.tender_id)
        
        active_criteria = []
        for c in criteria_list:
            db_criterion = TenderCriterion(
                id=f"{payload.tender_id}-{c.criterion_id}",
                tender_id=payload.tender_id,
                category=c.category,
                mandatory=c.mandatory,
                metric=c.metric,
                operator=c.operator,
                target_value=c.target_value
            )
            session.merge(db_criterion)
            active_criteria.append(db_criterion)
            
        session.commit()

        # STEP 2: EVALUATE BIDDER AGAINST RULES
        has_fails = False
        has_reviews = False

        for criterion in active_criteria:
            extracted_value = None
            confidence = 0.0
            method = "not_found"
            eval_status = "FAIL"
            
            # ROUTING LOGIC
            fuzzy_keywords = ["experience", "project", "similar", "nature"]
            is_fuzzy = any(kw in criterion.metric.lower() for kw in fuzzy_keywords) or \
                       any(kw in str(criterion.target_value).lower() for kw in fuzzy_keywords)

            if is_fuzzy or criterion.operator == "semantic_match":
                target_desc = str(criterion.target_value)
                score, _ = check_semantic_similarity(target_desc, payload.bidder_text)
                
                extracted_value = {"matched_text": "Semantic analysis executed", "score": round(score, 4)}
                confidence = round(score * 100, 2)
                method = "bge_m3_embedding"
                
                # Use dynamic thresholds from frontend
                if score >= payload.thresholds.pass_score:
                    eval_status = "PASS"
                elif score >= payload.thresholds.review_score:
                    eval_status = "NEEDS_REVIEW"
                else:
                    eval_status = "FAIL"
            else:
                crit_dict = {"metric": criterion.metric}
                val, conf, ext_method = dual_path_extraction(payload.bidder_text, crit_dict)
                
                if val is not None:
                    extracted_value = {"value": val}
                    confidence = round(conf * 100, 2) if conf <= 1.0 else conf
                    method = ext_method
                    
                    if criterion.operator == ">=" and isinstance(val, (int, float)):
                        eval_status = "PASS" if val >= float(criterion.target_value) else "FAIL"
                    elif criterion.operator == "==":
                        eval_status = "PASS" if str(val).strip().lower() == str(criterion.target_value).strip().lower() else "FAIL"
                    else:
                        eval_status = "PASS"

            # Generate natural language reason
            evidence_reason = generate_evidence_reason(
                criterion.metric, criterion.target_value, extracted_value, eval_status, method, confidence
            )
            
            # Save Evidence Node with Audit Metadata
            evidence = BidderEvidence(
                id=f"E-{str(uuid.uuid4())[:8]}",
                bidder_id=payload.bidder_id,
                criterion_id=criterion.id,
                document_hash="frontend_generated_hash", # Should be generated at ingestion
                extracted_value=extracted_value or {"value": "NOT FOUND"},
                extraction_method=method,
                confidence=confidence,
                evidence_reason=evidence_reason,
                officer_id=payload.officer_id
            )
            session.add(evidence)
            
            if criterion.mandatory:
                if eval_status == "FAIL":
                    has_fails = True
                elif eval_status == "NEEDS_REVIEW":
                    has_reviews = True
                
            evaluation_results.append({
                "criterion_id": criterion.id.split("-")[-1], # Clean ID for dashboard
                "metric": criterion.metric,
                "required": criterion.target_value,
                "evidence": extracted_value,
                "evidence_reason": evidence_reason,
                "confidence": confidence,
                "verdict": eval_status
            })

        # Calculate Final Verdict
        if has_fails:
            overall_verdict = "DISQUALIFIED"
        elif has_reviews:
            overall_verdict = "MANUAL_REVIEW_REQUIRED"
        else:
            overall_verdict = "QUALIFIED"

        session.commit()
        
        # STEP 3: RETURN THE EXACT DASHBOARD JSON
        return {
            "status": "success",
            "bidder_id": payload.bidder_id,
            "overall_verdict": overall_verdict,
            "audit_trail": {
                "evaluated_by": payload.officer_id,
                "timestamp": payload.upload_timestamp
            },
            "evidence_graph": evaluation_results
        }
        
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to process evaluation: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()