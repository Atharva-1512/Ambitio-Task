import os
import shutil
import uuid
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from typing import List, Optional

from backend.models import (
    Document, Chunk, DraftRequest, DraftResponse, 
    EditRequest, LearnedRule, RuleToggleRequest
)
from backend.database import DOCUMENTS, CHUNKS, RULES, save_rules, UPLOAD_DIR, chunk_text
from backend.ocr import process_document_ocr
from backend.rag import retrieve_evidence
from backend.generator import generate_grounded_draft
from backend.feedback import analyze_edits_and_extract_rule

# Initialize FastAPI App
app = FastAPI(
    title="Ambitio AI Intern Assessment - Document Understanding & Feedback Loop",
    description="Backend API for document ingestion, grounded RAG drafting, and edit learning.",
    version="1.0.0"
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Endpoints

@app.get("/api/documents", response_model=List[Document])
def get_documents():
    """Lists all processed and uploaded documents."""
    return list(DOCUMENTS.values())

@app.post("/api/documents/upload", response_model=Document)
async def upload_document(file: UploadFile = File(...)):
    """Uploads a document, parses it, and indexes it for RAG search."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Invalid file name.")
        
    doc_id = f"doc-{uuid.uuid4().hex[:8]}"
    file_path = os.path.join(UPLOAD_DIR, f"{doc_id}_{file.filename}")
    
    try:
        # Save file to disk
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Create temporary Document entry with "processing" status
        doc = Document(
            id=doc_id,
            name=file.filename,
            status="processing",
            raw_text="",
            structured_data={},
            file_type=file.content_type or "Unknown",
            created_at=datetime.utcnow().isoformat()
        )
        DOCUMENTS[doc_id] = doc
        
        # Perform OCR and text extraction
        raw_text, structured_data = process_document_ocr(file_path, file.filename)
        
        # Update Document in DB
        doc.raw_text = raw_text
        doc.structured_data = structured_data
        doc.status = "completed"
        DOCUMENTS[doc_id] = doc
        
        # Perform Chunking and index chunks
        chunk_text(doc)
        
        return doc
        
    except Exception as e:
        # Update status to failed
        if doc_id in DOCUMENTS:
            DOCUMENTS[doc_id].status = "failed"
        raise HTTPException(status_code=500, detail=f"Document processing failed: {str(e)}")

@app.post("/api/documents/{doc_id}/process", response_model=Document)
def force_reprocess(doc_id: str = Path(..., description="The document ID to reprocess")):
    """Forces reprocessing / OCR run on an existing document."""
    if doc_id not in DOCUMENTS:
        raise HTTPException(status_code=404, detail="Document not found.")
        
    doc = DOCUMENTS[doc_id]
    doc.status = "processing"
    
    try:
        # Find file in upload directory
        matching_files = [f for f in os.listdir(UPLOAD_DIR) if f.startswith(doc_id)]
        if not matching_files:
            # If it's a mock document, we can re-load it directly
            from backend.database import MOCK_DOCS
            for m in MOCK_DOCS:
                if m["id"] == doc_id:
                    doc.raw_text = m["raw_text"]
                    doc.structured_data = m["structured_data"]
                    doc.status = "completed"
                    # Re-chunk
                    # Remove old chunks
                    global CHUNKS
                    for i in range(len(CHUNKS)-1, -1, -1):
                        if CHUNKS[i].document_id == doc_id:
                            CHUNKS.pop(i)
                    chunk_text(doc)
                    return doc
            raise HTTPException(status_code=404, detail="Underlying file not found for processing.")
            
        file_path = os.path.join(UPLOAD_DIR, matching_files[0])
        raw_text, structured_data = process_document_ocr(file_path, doc.name)
        
        doc.raw_text = raw_text
        doc.structured_data = structured_data
        doc.status = "completed"
        DOCUMENTS[doc_id] = doc
        
        # Remove old chunks
        for i in range(len(CHUNKS)-1, -1, -1):
            if CHUNKS[i].document_id == doc_id:
                CHUNKS.pop(i)
                
        # Re-chunk
        chunk_text(doc)
        
        return doc
    except Exception as e:
        doc.status = "failed"
        raise HTTPException(status_code=500, detail=f"Reprocessing failed: {str(e)}")

@app.get("/api/retrieve", response_model=List[Chunk])
def retrieve_chunks(
    query: str = Query(..., description="Search query"),
    document_ids: List[str] = Query(..., description="Document IDs to filter by"),
    top_k: int = Query(5, description="Number of results to return")
):
    """Retrieves top-k evidence chunks from specified documents based on a search query."""
    return retrieve_evidence(query, document_ids, top_k)

@app.post("/api/draft", response_model=DraftResponse)
def generate_draft(request: DraftRequest):
    """Generates a draft document using retrieved evidence and active rules."""
    # Ensure selected documents exist
    valid_doc_ids = [doc_id for doc_id in request.document_ids if doc_id in DOCUMENTS]
    if not valid_doc_ids:
        raise HTTPException(status_code=400, detail="No valid document IDs selected.")
        
    # Generate search query based on task type to pull relevant context
    query_map = {
        "title_review": "parties agreement date contract sum liability penalties governing law arbitration signatures",
        "case_summary": "deposition facts background incident parties testimony sequence of events dates",
        "memo": "summary analysis issue recommendation risk warning clause terms details contract",
        "checklist": "requirements action items dates milestones signatures payments permits inspections weep holes"
    }
    search_query = query_map.get(request.task_type, request.custom_instructions or "details")
    
    # Retrieve evidence chunks
    evidence = retrieve_evidence(search_query, valid_doc_ids, top_k=6)
    
    # Generate draft
    try:
        response = generate_grounded_draft(
            task_type=request.task_type,
            retrieved_chunks=evidence,
            custom_instructions=request.custom_instructions
        )
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Draft generation failed: {str(e)}")

@app.post("/api/edits", response_model=LearnedRule)
def submit_draft_edits(request: EditRequest):
    """Submits the original vs. edited draft to analyze differences and learn a reusable rule."""
    if not request.original_draft or not request.edited_draft:
        raise HTTPException(status_code=400, detail="Original draft and edited draft must not be empty.")
        
    try:
        new_rule = analyze_edits_and_extract_rule(
            original_draft=request.original_draft,
            edited_draft=request.edited_draft,
            task_type=request.task_type
        )
        return new_rule
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Rule learning failed: {str(e)}")

@app.get("/api/rules", response_model=List[LearnedRule])
def get_rules():
    """Lists all learned feedback rules."""
    return list(RULES.values())

@app.post("/api/rules/{rule_id}/toggle", response_model=LearnedRule)
def toggle_rule(rule_id: str, request: RuleToggleRequest):
    """Enables or disables a specific learned rule."""
    if rule_id not in RULES:
        raise HTTPException(status_code=404, detail="Rule not found.")
        
    RULES[rule_id].is_active = request.is_active
    save_rules()
    return RULES[rule_id]

@app.delete("/api/rules/{rule_id}")
def delete_rule(rule_id: str):
    """Deletes a learned rule permanently."""
    if rule_id not in RULES:
        raise HTTPException(status_code=404, detail="Rule not found.")
        
    del RULES[rule_id]
    save_rules()
    return {"status": "success", "message": f"Rule {rule_id} deleted successfully."}

# Mount Frontend Static Files last
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
os.makedirs(frontend_dir, exist_ok=True)

# Helper serving index.html at root
@app.get("/")
def read_index():
    index_file = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_file):
        from fastapi.responses import FileResponse
        return FileResponse(index_file)
    return {"status": "backend_running", "message": "Create index.html in frontend folder to view UI."}

# Serve CSS/JS files
app.mount("/", StaticFiles(directory=frontend_dir), name="static")

if __name__ == "__main__":
    import uvicorn
    # Default port is 8000
    uvicorn.run(app, host="127.0.0.1", port=8000)
