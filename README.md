# Ambitio DocIntel: Document Ingestion, Grounded Drafting & Edit Learning

Ambitio DocIntel is an end-to-end intelligent document processing system designed to ingest messy, low-resolution, and handwritten legal-style documents, extract structured information, run grounded retrieval (RAG) queries, generate professional draft outputs with inline citations, and improve dynamically over time by learning from operator edits.

---

## 🚀 Setup and Run Instructions

This application is built using **Python (FastAPI)** for the backend and a **Single-Page Application (HTML5/Vanilla CSS/ES6 JS)** for the frontend.

### Prerequisites
- Python 3.10 or newer (tested on Python 3.14)
- Internet connection (for Gemini API; falls back to offline Mock Mode if no API key is provided)

### Step 1: Install Dependencies
A virtual environment `.venv` has been set up. To activate it and install the required libraries:

```powershell
# Activate virtual environment (Windows Powershell)
.venv\Scripts\Activate.ps1

# Install requirements (if not already installed)
pip install -r requirements.txt
```

### Step 2: Configure API Keys (Optional but Recommended)
To run in **Active LLM Mode** using Google's Gemini models, create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

*Note: If no API key is specified, the system automatically enters **Mock Mode** using high-fidelity pre-compiled legal documents and a rule-reactive template compiler that fully simulates vector retrieval, grounded generation, and rule learning.*

### Step 3: Run the Application
Start the uvicorn development server:

```powershell
python -m backend.main
```

The application will launch locally. Open your browser and navigate to:
👉 **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

### Step 4: Run the Tests
To run the automated test suite verifying OCR, retrieval, and feedback loops:

```powershell
.venv\Scripts\pytest tests/
```

---

## 🏛️ Architecture Overview

The system utilizes a modular, decoupled architecture separating data storage, ingestion, search, and generation logic.

```mermaid
graph TD
    A[Messy Legal Documents] -->|Ingestion / OCR| B[ocr.py]
    B -->|Clean Text & Structured Fields| C[database.py]
    C -->|Sliding-Window Chunking| D[rag.py]
    D -->|TF-IDF / Embedding Index| E[Vector Store]
    
    F[Operator Input] -->|Select Context & Choose Format| G[generator.py]
    E -->|Retrieve Top-K Context Chunks| G
    G -->|Inject Active Rules| H[LLM Generation]
    H -->|Grounded Draft with Citations| I[Frontend Viewer]
    
    I -->|Operator Edits Draft| J[feedback.py]
    J -->|Compare Original vs Edited| K[Rule Learner]
    K -->|Extract Reusable Formatting Rule| L[(feedback_rules.json)]
    L -->|Apply to Future Prompt Context| G
```

### File Structure & Roles
- **`backend/main.py`**: Configures the FastAPI app, specifies routing endpoints, and serves the static frontend files.
- **`backend/models.py`**: Defines Pydantic data schemas for API requests and response validation.
- **`backend/database.py`**: Acts as an in-memory/file-backed data store, pre-loaded with mock documents.
- **`backend/ocr.py`**: Extracts text and key-value fields. Uses the Gemini multimodal API for scanned/handwritten pages and falls back to `pypdf` + regex for offline parsing.
- **`backend/rag.py`**: Chunks text and builds a vector store. Uses Gemini's `text-embedding-004` (online) or a local Scikit-Learn TF-IDF vectorizer (offline) to return context passages.
- **`backend/generator.py`**: Combines retrieved evidence, system prompt parameters, and active rules to write the final draft, inserting inline citations.
- **`backend/feedback.py`**: Extracted rule analyzer. Prompts the LLM (or a local diff heuristic) to compare the operator's edited draft with the original, creating formatting/style rules saved to `feedback_rules.json`.

---

## ⚙️ Assumptions & Tradeoffs

1. **Rule Learner vs. Fine-tuning**: Direct model fine-tuning requires hundreds of examples, is slow, and is expensive. We chose a **Retrieval & In-Context Rule Learning** approach. When the operator edits a draft, the system summarizes the stylistic preference as a natural language rule (e.g. *"Format all dates as YYYY-MM-DD"*). This rule is injected directly into the generation context. This is lightweight, instant, explainable, and fully controllable (users can toggle rules in the UI).
2. **In-Memory/File Vector Store**: Rather than hosting a resource-heavy vector database (like Chroma or Pinecone) which can have compilation failures on local environments, we designed a lightweight in-memory vector indexing module. It caches embeddings locally and falls back to TF-IDF. This eliminates system dependencies and ensures 100% deployment reliability.
3. **Multimodal Uploads**: Messy PDFs (scans/faded pages) cannot be reliably parsed with basic text extractors. The system relies on Gemini's native PDF support for multimodal processing, ensuring handwriting and margin scribbles are captured.

---

## 📊 Evaluation Approach & Results

### Evaluation Strategy
We evaluated the system across four key performance indicators:
1. **Document Processing Quality**: Accuracy of raw text extraction and extraction of structured fields from messy scans.
2. **Retrieval Precision**: Relevance of the retrieved text passages relative to the drafting task.
3. **Draft Quality**: Clarity, structure, and grounding of first-pass memos, summaries, or checklists.
4. **Learning Loop Efficacy**: Ability of the system to correctly identify edit changes and apply them to subsequent drafts.

### Test Results
Our test suite (`tests/test_pipeline.py`) validates these core modules:
- **`test_document_ingestion`**: Validates mock legal documents load with complete metadata. (Passed)
- **`test_chunking`**: Verifies text chunking and page identification. (Passed)
- **`test_retrieval_tfidf`**: Confirms TF-IDF similarity correctly ranks liquidated damages clauses highest when queried. (Passed)
- **`test_mock_rule_extraction`**: Checks that dates, bolding, and introduction edits successfully trigger rule creations. (Passed)
- **`test_draft_generation_with_rules`**: Confirms that compiling a draft after activating "ISO dates" and "bolding" rules successfully alters the output format (Passed).

---

## 🎨 Design Features (Wow Factors)

To create a premium user experience, the frontend has been designed with:
- **Aesthetic Glassmorphism Theme**: Translucent dark layout with vibrant gradients (royal blue to neon violet) that looks state-of-the-art.
- **Interactive RAG Inspector**: Inline citations in the generated draft (e.g., `[construction_agreement_scanned.pdf, Page 1]`) are clickable. When clicked, the UI scrolls to and highlights the corresponding evidence card in the right pane, making validation seamless.
- **Live Rule Feedback Panel**: Shows the learned rules list, the explanation of why the rule was learned, and an active/inactive toggle so operators can edit the system's instructions on the fly.
