import os
import json
import uuid
from datetime import datetime
from typing import Dict, List, Any
from backend.models import Document, Chunk, LearnedRule

# Directory Setup
DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
RULES_FILE = os.path.join(DATA_DIR, "feedback_rules.json")

os.makedirs(UPLOAD_DIR, exist_ok=True)

# In-Memory Stores
DOCUMENTS: Dict[str, Document] = {}
CHUNKS: List[Chunk] = []
RULES: Dict[str, LearnedRule] = {}

# Mock Documents Definition
MOCK_DOCS = [
    {
        "id": "mock-construction-contract",
        "name": "construction_agreement_scanned.pdf",
        "file_type": "PDF (Scanned, Low-Res)",
        "raw_text": """AGREEMENT FOR CONSTRUCTION SERVICES
This Agreement (the "Contract") is made and entered into this 14th day of October, 2021 (the "Effective Date"), by and between ACME DEVELOPMENT CORP. ("Owner"), having its principal place of business at 100 Plaza Way, Suite 400, and BUILDCRAFT PARTNERS LLC ("Contractor"), located at 450 Industrial Parkway.

WHEREAS, Owner desires to retain Contractor to perform certain construction services as set forth herein, and Contractor agrees to perform such services.

1. SCOPE OF WORK. Contractor shall perform all work described in Exhibit A (the "Project"). Work includes foundation grading, structural steel erection, and initial utility hookups.
[Handwritten scribble on margin: "Verify water line depth is min 4 feet! - R.J."]
[Faded text] Contractor shall perform the work in a professional manner and in compliance with all local zoning ordinances.

2. CONTRACT SUM & PAYMENT. The Owner shall pay the Contractor the total sum of $1,250,000 (One Million Two Hundred Fifty Thousand Dollars) for the complete performance of the work. Payments shall be made in installments based on project milestones:
- 10% mobilization deposit ($125,000)
- 30% upon foundation completion
- 40% upon structural framing completion
- 20% final completion and inspection
[Handwritten scribble: "Milestone payments subject to 5% retention fee. Hold until final signoff."]

3. TIME OF PERFORMANCE. The Contractor shall commence work on November 1, 2021, and shall achieve substantial completion of the project no later than December 1, 2022 (the "Completion Date"). Time is of the essence.
[Handwritten scribble next to Completion Date: "Extended to Feb 15, 2023 due to supply chain delay. Approved by Acme PM 05/12/22."]

4. LIQUIDATED DAMAGES. If the Contractor fails to achieve substantial completion by the Completion Date, Contractor shall pay Owner the sum of $500 (five hundred dollars) [partially blurred: "per day"] as liquidated damages, and not as a penalty, for each calendar day of delay until the work is substantially complete.

5. GOVERNING LAW. This Contract shall be governed by, and construed in accordance with, the laws of the State of Delaware, without regard to its conflict of law principles.

6. DISPUTE RESOLUTION. Any controversy or claim arising out of or relating to this Contract, or the breach thereof, shall be settled by binding arbitration in Wilmington, Delaware, in accordance with the rules of the American Arbitration Association (AAA).

IN WITNESS WHEREOF, the parties hereto have executed this Agreement as of the date first written above.
Signed,
Acme Development Corp: By: [Signature: Arthur Pendelton] Arthur Pendelton, VP Construction
BuildCraft Partners LLC: By: [Signature: Marcus Vance] Marcus Vance, Managing Director""",
        "structured_data": {
            "parties": ["Acme Development Corp. (Owner)", "BuildCraft Partners LLC (Contractor)"],
            "agreement_date": "2021-10-14",
            "project_value": "$1,250,000",
            "completion_date": "2022-12-01 (Extended to 2023-02-15 via handwritten amendment)",
            "liquidated_damages": "$500 per day of delay",
            "governing_law": "Delaware",
            "dispute_resolution": "Binding Arbitration in Wilmington, DE (AAA Rules)",
            "handwritten_annotations": [
                "Verify water line depth is min 4 feet! - R.J. (Section 1)",
                "Milestone payments subject to 5% retention fee. Hold until final signoff. (Section 2)",
                "Completion Date extended to Feb 15, 2023 due to supply chain delay. Approved by Acme PM 05/12/22. (Section 3)"
            ]
        }
    },
    {
        "id": "mock-eviction-notice",
        "name": "landlord_rent_increase_notice.png",
        "file_type": "Image (Faded Scan)",
        "raw_text": """NOTICE OF RENT INCREASE AND LEASE AMENDMENT
Date: May 12, 2023
To: Tenant Robert Chen
Address: Apartment 4B, 742 Evergreen Terrace, Springfield
From: Landlord Vanguard Properties LLC

Dear Tenant Chen,
Please take notice that pursuant to the terms of your residential lease agreement, your monthly rent will be increased from the current rate of $2,400 (Two Thousand Four Hundred Dollars) to the new rate of $2,750 (Two Thousand Seven Hundred Fifty Dollars) per month.

This rent increase represents a 14.5% adjustment.
The change shall become effective on July 1, 2023 (the "Effective Date").

[Handwritten annotation on side: "Wait, isn't local rent control cap 10%? Check city municipal code Sec 402-A! Call tenant union."]
[Handwritten scribble: "Spoke with landlord agent Brenda on 5/18 - she claims rent control doesn't apply because building built post-2015. Need to verify building permit dates."]

If you do not agree to pay this new rental rate, you must vacate the premises on or before June 30, 2023, in accordance with the notice provisions of your lease. Payment of the new rent amount on July 1, 2023 will constitute acceptance of these terms.

If you have any questions, please contact our leasing office at 555-0199 or email rent@vanguardprop.com.

Sincerely,
Property Management Department
Vanguard Properties LLC""",
        "structured_data": {
            "landlord": "Vanguard Properties LLC",
            "tenant": "Robert Chen",
            "property_address": "Apartment 4B, 742 Evergreen Terrace, Springfield",
            "notice_date": "2023-05-12",
            "current_rent": "$2,400",
            "new_rent": "$2,750",
            "increase_amount": "$350 (14.5% increase)",
            "effective_date": "2023-07-01",
            "handwritten_annotations": [
                "Wait, isn't local rent control cap 10%? Check city municipal code Sec 402-A! Call tenant union.",
                "Spoke with landlord agent Brenda on 5/18 - she claims rent control doesn't apply because building built post-2015. Need to verify building permit dates."
            ]
        }
    },
    {
        "id": "mock-court-transcript",
        "name": "court_deposition_extract.txt",
        "file_type": "Plain Text (OCR Output)",
        "raw_text": """SUPERIOR COURT OF THE STATE OF CALIFORNIA
FOR THE COUNTY OF LOS ANGELES
STATE OF CALIFORNIA, Plaintiff, vs. GREGORY JAMISON, Defendant.
Case No. 22-CV-804
DEPOSITION OF DR. ARTHUR VANCE
Date: March 8, 2022
Location: 900 Wilshire Boulevard, Los Angeles, CA
Reporter: Cheryl Higgins, CSR No. 9044

EXCERPT OF TESTIMONY (Pages 45-47):
Q: Dr. Vance, can you describe the structural integrity of the retaining wall prior to the failure on January 14?
A: Yes. Based on our core sample drills, we noted a significant pocket of moisture ingress directly behind the secondary support column. This suggests that the weep holes were clogged, or perhaps never installed in accordance with the approved architectural plans.
Q: In your professional opinion, would a standard inspection have caught this?
A: [Unclear] Yes, if they used ground-penetrating radar. However, a simple visual inspection would not have revealed the water accumulation, only the surface cracking, which at that point was less than 2 millimeters wide.
Q: And whose responsibility was it to inspect these weep holes?
[Objection by Mr. Hastings: Calls for legal conclusion, lack of foundation.]
A: Typically, the site inspector signs off on concrete pours. Our records show the final pour inspection was signed by a J. Mercer on September 4, 2020.
[Handwritten scribble: "J. Mercer was subcontractor's cousin. Check potential conflict of interest!"]""",
        "structured_data": {
            "court_jurisdiction": "Superior Court of California, County of Los Angeles",
            "case_name": "State of California v. Gregory Jamison",
            "case_number": "22-CV-804",
            "deponent": "Dr. Arthur Vance (Forensic Expert)",
            "deposition_date": "2022-03-08",
            "key_findings": "Moisture ingress behind secondary column due to clogged or missing weep holes. Site inspector J. Mercer signed off on concrete pour on 2020-09-04.",
            "handwritten_annotations": [
                "J. Mercer was subcontractor's cousin. Check potential conflict of interest!"
            ]
        }
    }
]

def load_rules():
    global RULES
    if os.path.exists(RULES_FILE):
        try:
            with open(RULES_FILE, "r") as f:
                data = json.load(f)
                RULES = {k: LearnedRule(**v) for k, v in data.items()}
        except Exception as e:
            print(f"Error loading rules: {e}")
            RULES = {}
    else:
        # Save empty rules list
        save_rules()

def save_rules():
    try:
        with open(RULES_FILE, "w") as f:
            json.dump({k: v.model_dump() for k, v in RULES.items()}, f, indent=4)
    except Exception as e:
        print(f"Error saving rules: {e}")

def init_db():
    global DOCUMENTS, CHUNKS
    # Populate mock documents
    for m_doc in MOCK_DOCS:
        doc = Document(
            id=m_doc["id"],
            name=m_doc["name"],
            status="completed",
            raw_text=m_doc["raw_text"],
            structured_data=m_doc["structured_data"],
            file_type=m_doc["file_type"],
            created_at=datetime.utcnow().isoformat()
        )
        DOCUMENTS[doc.id] = doc
        
        # Pre-chunk mock documents
        chunk_text(doc)
    
    # Load learned rules from file
    load_rules()

def chunk_text(doc: Document, size: int = 500, overlap: int = 100):
    global CHUNKS
    text = doc.raw_text
    
    # Simple sliding window chunker
    start = 0
    page_num = 1
    chunk_index = 0
    
    # Estimate pages by splitting on form feeds or approximate character sizes (1500 chars/page)
    # If document has explicit references to pages or sections, we can detect it.
    paragraphs = text.split("\n\n")
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        
        # Check if this paragraph contains a page delimiter
        if "EXCERPT OF TESTIMONY (Pages" in para or "EXCERPT OF TESTIMONY" in para:
            page_num = 45 # Custom hardcoded mapping for the deposition
        
        # If a single paragraph is too large, split it, otherwise keep it whole
        if len(para) <= size:
            chunk_id = f"{doc.id}-chunk-{chunk_index}"
            CHUNKS.append(Chunk(
                id=chunk_id,
                document_id=doc.id,
                document_name=doc.name,
                page_number=page_num,
                text=para
            ))
            chunk_index += 1
        else:
            # Sub-chunking
            sub_start = 0
            while sub_start < len(para):
                sub_end = min(sub_start + size, len(para))
                sub_text = para[sub_start:sub_end]
                chunk_id = f"{doc.id}-chunk-{chunk_index}"
                CHUNKS.append(Chunk(
                    id=chunk_id,
                    document_id=doc.id,
                    document_name=doc.name,
                    page_number=page_num,
                    text=sub_text
                ))
                chunk_index += 1
                sub_start += (size - overlap)
                
        # Simple heuristic to increment page numbers
        if chunk_index > 0 and chunk_index % 3 == 0:
            # Only increment page number if it's not the court transcript which has specific pages
            if "deposition" not in doc.name:
                page_num += 1

# Initialize database on import
init_db()
