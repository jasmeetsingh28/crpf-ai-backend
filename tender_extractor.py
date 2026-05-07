import json
import logging
from typing import List, Any
from pydantic import BaseModel
from openai import OpenAI

logger = logging.getLogger(__name__)

client = OpenAI(
    api_key="PASTE_YOUR_GROQ_KEY_HERE", 
    base_url="https://api.groq.com/openai/v1"
)

# 1. Teach Pydantic exactly what a single rule looks like
class Criterion(BaseModel):
    criterion_id: str
    category: str
    mandatory: bool
    metric: str
    operator: str
    target_value: Any # Can be a string ("CCTV") or a number (50000000)

# 2. Tell Pydantic that the extraction is a LIST of these specific objects
class TenderExtraction(BaseModel):
    criteria: List[Criterion]

def extract_tender_criteria(tender_text: str, tender_id: str):
    prompt = f"""
    Extract the mandatory eligibility criteria from the following tender text.
    Return ONLY a valid JSON object strictly matching this exact structure:
    {{
      "criteria": [
        {{
          "criterion_id": "C-01",
          "category": "financial",
          "mandatory": true,
          "metric": "annual_turnover",
          "operator": ">=",
          "target_value": 50000000
        }}
      ]
    }}
    
    IMPORTANT RULES:
    1. VALID JSON ONLY: Ensure every single key, string, and operator is properly wrapped in double quotes. Do NOT write "operator": >=, it must be "operator": ">=".
    2. OPERATORS: The `operator` field MUST ONLY be one of these strings: ">=", "<=", "==", or "semantic_match".
    3. TEXT/EXPERIENCE: If the requirement is text-based (like "projects of a similar nature" or "valid GST"), you MUST set the operator to "semantic_match" or "==".
    4. ACTUAL VALUES: If a criterion mentions "similar nature", the `target_value` MUST be the actual type of project required (e.g., "Installation of CCTV Systems").
    
    Tender Text:
    {tender_text}
    """
    
    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant", 
            response_format={ "type": "json_object" },
            messages=[
                {"role": "system", "content": "You are a precise procurement extraction system. Output perfectly formatted, valid JSON only."},
                {"role": "user", "content": prompt}
            ]
        )
        
        extracted_data = json.loads(response.choices[0].message.content)
        
        if isinstance(extracted_data, list):
            extracted_data = {"criteria": extracted_data}
            
        # Pydantic will now properly convert the dictionaries into Criterion objects!
        validated_data = TenderExtraction(**extracted_data)
        return validated_data.criteria
        
    except Exception as e:
        logger.error(f"LLM Extraction failed: {str(e)}")
        raise e