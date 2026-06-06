from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime

class Document(BaseModel):
    id: str
    name: str
    status: str  # "processing", "completed", "failed"
    raw_text: str
    structured_data: Dict[str, Any]  # extracted key-value pairs (parties, dates, etc.)
    file_type: str
    created_at: str

class Chunk(BaseModel):
    id: str
    document_id: str
    document_name: str
    page_number: int
    text: str
    score: Optional[float] = None  # Similarity score, set during retrieval

class DraftRequest(BaseModel):
    document_ids: List[str]
    task_type: str  # "title_review", "case_summary", "memo", "checklist"
    custom_instructions: Optional[str] = None

class DraftResponse(BaseModel):
    draft_text: str
    evidence: List[Chunk]
    rules_applied: List[str]

class EditRequest(BaseModel):
    document_ids: List[str]
    task_type: str
    original_draft: str
    edited_draft: str

class LearnedRule(BaseModel):
    id: str
    task_type: str
    rule_text: str
    explanation: str
    is_active: bool = True
    created_at: str

class RuleToggleRequest(BaseModel):
    is_active: bool
