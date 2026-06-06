import os
import uuid
import json
import google.generativeai as genai
from datetime import datetime
from typing import Dict, List, Tuple
from backend.models import LearnedRule
from backend.database import RULES, save_rules

# Setup Gemini if available
api_key = os.environ.get("GEMINI_API_KEY")

def analyze_edits_and_extract_rule(
    original_draft: str, 
    edited_draft: str, 
    task_type: str
) -> LearnedRule:
    """
    Compares original draft and edited draft, prompts Gemini to extract 
    a reusable formatting/stylistic rule, and stores it.
    """
    rule_text = ""
    explanation = ""
    
    # 1. Use LLM to extract rule if online
    if api_key:
        try:
            model = genai.GenerativeModel('gemini-2.5-flash')
            prompt = f"""
            You are a system feedback analyzer. Compare this AI-generated draft with the edited version updated by a human legal operator.
            
            Original Draft:
            \"\"\"{original_draft}\"\"\"
            
            Operator Edited Draft:
            \"\"\"{edited_draft}\"\"\"
            
            Identify a style, formatting, structure, or terminology preference shown by the operator.
            Extract ONE specific, reusable instruction/rule that, when appended to the prompt of the AI in future runs, would guide the AI to generate drafts matching the operator's style.
            
            Examples of reusable rules:
            - "Always format dates as YYYY-MM-DD in the summary table."
            - "Include a bulleted list of key dates immediately after the parties description."
            - "Do not write conversational introductions; start directly with the document title."
            - "Place liquidated damages in a callout block or bold text."
            
            Response MUST be a JSON object with this format:
            {{
                "rule_text": "The concise, reusable rule/instruction.",
                "explanation": "Brief explanation of what the operator changed that triggered this rule."
            }}
            """
            
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            
            result = json.loads(response.text)
            rule_text = result.get("rule_text", "")
            explanation = result.get("explanation", "")
            
        except Exception as e:
            print(f"Gemini rule extraction failed, using mock rule extractor: {e}")
            rule_text, explanation = run_mock_rule_extractor(original_draft, edited_draft)
    else:
        # 2. Local Fallback (Mock Heuristic Rule Extractor)
        rule_text, explanation = run_mock_rule_extractor(original_draft, edited_draft)

    # Save rule to state and file
    rule_id = f"rule-{uuid.uuid4().hex[:8]}"
    new_rule = LearnedRule(
        id=rule_id,
        task_type=task_type,
        rule_text=rule_text,
        explanation=explanation,
        is_active=True,
        created_at=datetime.utcnow().isoformat()
    )
    
    RULES[rule_id] = new_rule
    save_rules()
    
    return new_rule

def run_mock_rule_extractor(original: str, edited: str) -> Tuple[str, str]:
    """Generates a smart mock rule based on common edits for testing offline."""
    # Heuristic 1: ISO Date formatting
    # If operator replaced typical dates with YYYY-MM-DD
    if "-" in edited and not "-" in original and any(m in original for m in ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]):
        return (
            "Format all dates strictly using ISO standard (YYYY-MM-DD).",
            "Operator replaced verbal date formats (e.g. October 14, 2021) with standardized ISO format (2021-10-14)."
        )
    
    # Heuristic 2: Added bolding to key fields
    if "**" in edited and edited.count("**") > original.count("**") + 2:
        return (
            "Highlight all parties, amounts, and governing laws in bold double asterisks.",
            "Operator wrapped key legal terms, project values, and party names in bold formatting for scannability."
        )
        
    # Heuristic 3: Removed conversational padding
    if len(original) > len(edited) and (original.startswith("Here is") or original.startswith("Based on")):
        return (
            "Do not include introductory greetings or conversational padding. Start directly with the document title or header.",
            "Operator deleted introductory text ('Here is the draft review you requested...') to keep the memo clean and professional."
        )
        
    # Heuristic 4: Tables
    if "|" in edited and "|" not in original:
        return (
            "Present key dates and values in a structured Markdown table format.",
            "Operator converted paragraph list of key data into a readable Markdown table."
        )

    # Default Rule fallback
    return (
        "Present late penalty details and liquidated damages under a separate section called 'Penalties & Liabilities'.",
        "Operator moved default liquidated damages information from general clauses into a dedicated section."
    )
