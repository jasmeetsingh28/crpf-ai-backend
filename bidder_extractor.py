import re
import json
import logging
from openai import OpenAI

logger = logging.getLogger(__name__)

# Point the client to Groq's free servers
client = OpenAI(
    api_key="PASTE_YOUR_GROQ_KEY_HERE", 
    base_url="https://api.groq.com/openai/v1"
)

def dual_path_extraction(bidder_text: str, criterion: dict):
    metric = criterion.get("metric", "").lower()
    
    # -----------------------------------------
    # PATH 1: Deterministic Regex
    # -----------------------------------------
    symbolic_value = None
    if "turnover" in metric or "revenue" in metric:
        # Smarter Regex: Looks for Rs, INR, or just numbers near the word "turnover"
        match = re.search(r'(?:turnover|revenue)[\s\S]{0,80}?(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)', bidder_text.lower())
        if match:
            try:
                symbolic_value = float(match.group(1).replace(',', ''))
            except ValueError:
                pass
                
    # Add other Regex paths for GST, PAN, etc. here if needed...

    # -----------------------------------------
    # PATH 2: Neural LLM Fallback
    # -----------------------------------------
    neural_value = None
    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant", # Updated to the new, active model!
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are a data extraction bot. Find the requested metric in the text and return ONLY a JSON object like {\"value\": 35000000}. If not found, return {\"value\": null}."},
                {"role": "user", "content": f"Extract the numeric value for '{metric}' from this text: {bidder_text}"}
            ]
        )
        extracted_json = json.loads(response.choices[0].message.content)
        if extracted_json.get("value") is not None:
            neural_value = float(extracted_json.get("value"))
    except Exception as e:
        logger.warning(f"LLM fallback failed: {str(e)}")

    # -----------------------------------------
    # 3. Agreement Logic
    # -----------------------------------------
    extraction_method = "not_found"
    confidence = 0.0
    final_value = None
    
    if symbolic_value and neural_value and symbolic_value == neural_value:
        final_value = symbolic_value
        confidence = 0.98
        extraction_method = "dual_agreement"
    elif symbolic_value:
        final_value = symbolic_value
        confidence = 0.85
        extraction_method = "regex_only"
    elif neural_value:
        final_value = neural_value
        confidence = 0.75
        extraction_method = "llm_only"
        
    return final_value, confidence, extraction_method