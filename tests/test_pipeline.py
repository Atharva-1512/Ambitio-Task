import os
import pytest
from backend.models import Document, Chunk, DraftRequest, EditRequest, RuleToggleRequest
from backend.database import DOCUMENTS, CHUNKS, RULES, init_db, chunk_text
from backend.ocr import process_document_ocr
from backend.rag import retrieve_evidence
from backend.generator import generate_grounded_draft, generate_mock_draft
from backend.feedback import analyze_edits_and_extract_rule, run_mock_rule_extractor

@pytest.fixture(autouse=True)
def setup_database():
    """Initializes the database before each test."""
    init_db()

def test_document_ingestion():
    # Verify mock documents are loaded
    assert len(DOCUMENTS) >= 3
    assert "mock-construction-contract" in DOCUMENTS
    
    doc = DOCUMENTS["mock-construction-contract"]
    assert doc.status == "completed"
    assert "ACME DEVELOPMENT CORP" in doc.raw_text
    assert "parties" in doc.structured_data

def test_chunking():
    doc = DOCUMENTS["mock-construction-contract"]
    
    # Remove existing chunks for this doc
    global CHUNKS
    initial_count = len(CHUNKS)
    
    # Run chunking
    chunk_text(doc, size=300, overlap=50)
    
    # Verify new chunks are added
    new_chunks = [c for c in CHUNKS if c.document_id == doc.id]
    assert len(new_chunks) > 0
    assert any("BUILDCRAFT" in c.text for c in new_chunks)

def test_retrieval_tfidf():
    # Test text retrieval on mock construction contract
    query = "liquidated damages late penalty"
    results = retrieve_evidence(query, ["mock-construction-contract"], top_k=2)
    
    assert len(results) > 0
    # The highest scoring chunk should mention liquidated damages or $500
    assert any("liquidated damages" in r.text.lower() or "$500" in r.text for r in results)
    assert results[0].score is not None

def test_mock_rule_extraction():
    # Heuristic 1: ISO Date conversion
    orig = "This agreement is dated October 14, 2021."
    edited = "This agreement is dated 2021-10-14."
    
    rule, exp = run_mock_rule_extractor(orig, edited)
    assert "ISO" in rule or "YYYY-MM-DD" in rule
    assert "operator replaced" in exp.lower()
    
    # Heuristic 2: Bolding
    orig = "Acme Corp and BuildCraft LLC signed the contract."
    edited = "The contract was signed by **Acme Corp** and **BuildCraft LLC**."
    rule2, exp2 = run_mock_rule_extractor(orig, edited)
    assert "bold" in rule2.lower()
    
    # Heuristic 3: Remove introductions
    orig = "Here is the draft review you requested. The contract governs..."
    edited = "The contract governs..."
    rule3, exp3 = run_mock_rule_extractor(orig, edited)
    assert "introductory" in rule3.lower() or "padding" in rule3.lower()

def test_draft_generation_with_rules():
    # Retrieve mock contract chunks
    chunks = [c for c in CHUNKS if c.document_id == "mock-construction-contract"]
    
    # 1. Base generation (no rules)
    draft_no_rules = generate_mock_draft("title_review", chunks, active_rules=[])
    assert "October 14, 2021" in draft_no_rules
    assert "**Acme Development Corp.**" not in draft_no_rules
    
    # 2. Apply ISO dates and bolding rules
    rules = [
        "Format all dates strictly using ISO standard (YYYY-MM-DD).",
        "Highlight all parties, amounts, and governing laws in bold double asterisks."
    ]
    draft_with_rules = generate_mock_draft("title_review", chunks, active_rules=rules)
    assert "2021-10-14" in draft_with_rules
    assert "**Acme Development Corp.**" in draft_with_rules
    assert "October 14, 2021" not in draft_with_rules
