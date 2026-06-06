import os
import re
import google.generativeai as genai
from pypdf import PdfReader
from typing import Tuple, Dict, Any
from backend.models import Document

# Retrieve API key
api_key = os.environ.get("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

def process_document_ocr(file_path: str, filename: str) -> Tuple[str, Dict[str, Any]]:
    """
    Ingests a file, performs text extraction/OCR, and extracts structured fields.
    Returns a tuple of (raw_text, structured_data).
    """
    file_ext = os.path.splitext(filename)[1].lower()
    
    # 1. Check if Gemini API is available for advanced multi-modal OCR
    if api_key:
        try:
            # We use gemini-2.5-flash for fast and high-quality multimodal extraction
            model = genai.GenerativeModel('gemini-2.5-flash')
            
            # For PDF/image files, upload using the File API or pass directly
            # For simplicity and robustness, upload the file first
            sample_file = genai.upload_file(path=file_path)
            
            prompt = """
            Analyze this legal-style document. Extract:
            1. All visible text. Pay close attention to handwritten notes, annotations, scribbles in margins, and signatures.
            2. Structured metadata in JSON format.
            
            Your response must be a valid JSON with the following structure:
            {
               "raw_text": "The full text extracted, including handwritten notes marked as [Handwritten scribble: ...]",
               "structured_data": {
                   "parties": ["list of parties identified"],
                   "dates": {"agreement_date": "YYYY-MM-DD or null", "completion_date": "date or null", "effective_date": "date or null"},
                   "financial_details": {"project_value": "amount or null", "rent_increase": "amount or null", "penalties": "details or null"},
                   "governing_law": "state/country or null",
                   "handwritten_annotations": ["list of any handwritten notes or scribbles extracted"]
               }
            }
            """
            
            response = model.generate_content(
                [sample_file, prompt],
                generation_config={"response_mime_type": "application/json"}
            )
            
            # Clean up the file on Generative AI servers
            try:
                genai.delete_file(sample_file.name)
            except Exception:
                pass
                
            import json
            result = json.loads(response.text)
            return result.get("raw_text", ""), result.get("structured_data", {})
            
        except Exception as e:
            print(f"Gemini API OCR failed, falling back to local processing: {e}")
            # Fall back to local parser if Gemini upload fails

    # 2. Local Fallback (Mock/Rule-based processing)
    # Check if this is a known mock document and return pre-populated data
    from backend.database import MOCK_DOCS
    for m in MOCK_DOCS:
        if filename == m["name"] or m["id"] in file_path:
            return m["raw_text"], m["structured_data"]
            
    # For new files, perform local extraction
    raw_text = ""
    structured_data = {
        "parties": [],
        "agreement_date": None,
        "governing_law": None,
        "extracted_values": {},
        "handwritten_annotations": [],
        "note": "Extracted locally via PyPDF. Scanned images/handwriting require a GEMINI_API_KEY."
    }
    
    if file_ext == '.pdf':
        try:
            reader = PdfReader(file_path)
            text_runs = []
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text_runs.append(page_text)
            raw_text = "\n\n".join(text_runs)
        except Exception as e:
            raw_text = f"Error parsing PDF file: {e}"
    elif file_ext in ['.txt', '.csv', '.json']:
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                raw_text = f.read()
        except Exception as e:
            raw_text = f"Error reading text file: {e}"
    else:
        raw_text = f"[Image/Binary File: {filename}] Uploaded but couldn't parse text locally. Please add GEMINI_API_KEY for OCR."
        structured_data["note"] = "OCR failed: No GEMINI_API_KEY configured."
        return raw_text, structured_data

    # Perform basic rule-based regex extraction for metadata
    if raw_text:
        # Parties heuristic
        parties_match = re.findall(r'(?:between|by and between)\s+([A-Z][A-Za-z\s,\.\"]+?)\s+(?:and|&)\s+([A-Z][A-Za-z\s,\.\"]+?)(?:\.|\b|,|\n)', raw_text)
        if parties_match:
            structured_data["parties"] = list(parties_match[0])
            
        # Dates heuristic (look for YYYY-MM-DD or Month DD, YYYY)
        dates_match = re.findall(r'(\b\d{1,2}[thstnd]{0,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}|\b\d{4}-\d{2}-\d{2})', raw_text)
        if dates_match:
            structured_data["agreement_date"] = dates_match[0]
            
        # Governing law heuristic
        law_match = re.search(r'(?:governed by|governed by and construed in accordance with)[,\s]+(?:the laws of\s+)?(?:the State of\s+)?([A-Z][a-zA-Z\s]+)', raw_text, re.IGNORECASE)
        if law_match:
            structured_data["governing_law"] = law_match.group(1).strip()
            
        # Value heuristic
        value_match = re.findall(r'\$\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})?', raw_text)
        if value_match:
            structured_data["extracted_values"]["monetary_amounts"] = list(set(value_match))

    return raw_text, structured_data
