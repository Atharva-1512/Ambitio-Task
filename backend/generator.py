import os
import google.generativeai as genai
from typing import List
from backend.models import Chunk, DraftResponse
from backend.database import RULES

# Setup Gemini if available
api_key = os.environ.get("GEMINI_API_KEY")

def generate_grounded_draft(
    task_type: str, 
    retrieved_chunks: List[Chunk], 
    custom_instructions: str = None
) -> DraftResponse:
    """
    Generates a draft grounded in retrieved evidence.
    Applies active learned rules to structure and format the draft.
    """
    # 1. Fetch active rules for this task type (or global ones)
    active_rules = [r for r in RULES.values() if r.is_active and (r.task_type == task_type or r.task_type == "global")]
    rule_texts = [r.rule_text for r in active_rules]

    # Combine context text
    context_text = "\n\n".join([
        f"--- Source: {c.document_name} (Page {c.page_number}) ---\n{c.text}" 
        for c in retrieved_chunks
    ])
    
    # 2. Online Mode using Gemini API
    if api_key:
        try:
            model = genai.GenerativeModel('gemini-2.5-flash')
            
            rules_instruction = ""
            if rule_texts:
                rules_instruction = "\nYou MUST follow these stylistic/formatting rules extracted from past user edits:\n" + \
                                    "\n".join([f"- {r}" for r in rule_texts])
            
            prompt = f"""
            You are a professional legal operations AI assistant. Your goal is to draft a grounded {task_type.upper().replace('_', ' ')} based ONLY on the following source materials.
            
            RETRIVED EVIDENCE CONTEXT:
            {context_text}
            
            CUSTOM OPERATOR INSTRUCTIONS:
            {custom_instructions or "None"}
            {rules_instruction}
            
            IMPORTANT GROUNDING RULES:
            1. You must ONLY use facts stated in the retrieved evidence. Do not assume or extrapolate.
            2. If a detail is missing, state: "Not mentioned in source documents."
            3. Cite your sources inline using format: [DocumentName, Page X] at the end of sentences that use that evidence.
            4. Keep the tone formal, professional, and clear.
            
            Generate the draft now:
            """
            
            response = model.generate_content(prompt)
            return DraftResponse(
                draft_text=response.text,
                evidence=retrieved_chunks,
                rules_applied=rule_texts
            )
            
        except Exception as e:
            print(f"Gemini draft generation failed, falling back to mock generator: {e}")
            # Fall back to mock generator

    # 3. Offline Mode (Rule-Reactive Mock Generator)
    draft_text = generate_mock_draft(task_type, retrieved_chunks, rule_texts, custom_instructions)
    return DraftResponse(
        draft_text=draft_text,
        evidence=retrieved_chunks,
        rules_applied=rule_texts
    )

def generate_mock_draft(task_type: str, chunks: List[Chunk], active_rules: List[str], custom_instructions: str = None) -> str:
    """
    Generates high-quality mock draft texts that adapt dynamically based on active rules.
    This simulates actual prompt injection behavior offline.
    """
    # Detect which document we are summarizing
    doc_names = list(set([c.document_name for c in chunks]))
    doc_name = doc_names[0] if doc_names else "document_review.pdf"
    
    # Determine the base content based on the document type
    is_construction = "construction" in doc_name or any("ACME" in c.text for c in chunks)
    is_eviction = "landlord" in doc_name or any("Vanguard" in c.text for c in chunks)
    is_court = "deposition" in doc_name or any("Vance" in c.text for c in chunks)
    
    # Setup styling flags based on active rules
    use_iso_dates = any("ISO" in r or "YYYY-MM-DD" in r for r in active_rules)
    use_bolding = any("bold" in r.lower() or "asterisks" in r.lower() for r in active_rules)
    no_intro = any("conversational" in r.lower() or "padding" in r.lower() or "introductions" in r.lower() for r in active_rules)
    use_table = any("table" in r.lower() for r in active_rules)
    dedicated_penalty_sec = any("Penalties & Liabilities" in r or "late penalty" in r.lower() for r in active_rules)
    
    # Define values depending on formatting flags
    date_agreement = "2021-10-14" if use_iso_dates else "October 14, 2021"
    date_completion = "2022-12-01 (Extended to 2023-02-15)" if use_iso_dates else "December 1, 2022 (Extended to February 15, 2023)"
    date_rent_eff = "2023-07-01" if use_iso_dates else "July 1, 2023"
    date_notice = "2023-05-12" if use_iso_dates else "May 12, 2023"
    date_dep = "2022-03-08" if use_iso_dates else "March 8, 2022"
    
    val_owner = "**Acme Development Corp.**" if use_bolding else "Acme Development Corp."
    val_contractor = "**BuildCraft Partners LLC**" if use_bolding else "BuildCraft Partners LLC"
    val_sum = "**$1,250,000**" if use_bolding else "$1,250,000"
    val_penalty = "**$500 per day**" if use_bolding else "$500 per day"
    
    val_landlord = "**Vanguard Properties LLC**" if use_bolding else "Vanguard Properties LLC"
    val_tenant = "**Robert Chen**" if use_bolding else "Robert Chen"
    val_new_rent = "**$2,750**" if use_bolding else "$2,750"
    val_old_rent = "**$2,400**" if use_bolding else "$2,400"
    
    val_case = "**State of California v. Gregory Jamison**" if use_bolding else "State of California v. Gregory Jamison"
    val_deponent = "**Dr. Arthur Vance**" if use_bolding else "Dr. Arthur Vance"

    # Assemble drafts based on task_type
    sections = []
    
    # Introductory paragraph (can be removed by rule)
    intro_txt = f"Here is the draft {task_type.replace('_', ' ')} based on {doc_name}."
    
    if task_type == "title_review" or task_type == "case_summary":
        if is_construction:
            sections.append(f"# Title Review / Fact Summary: Construction Agreement\n")
            
            # Key Details List or Table
            if use_table:
                sections.append(
                    "| Parameter | Value | Reference |\n"
                    "| :--- | :--- | :--- |\n"
                    f"| Owner | {val_owner} | {doc_name}, Page 1 |\n"
                    f"| Contractor | {val_contractor} | {doc_name}, Page 1 |\n"
                    f"| Effective Date | {date_agreement} | {doc_name}, Page 1 |\n"
                    f"| Contract Sum | {val_sum} | {doc_name}, Page 1 |\n"
                    f"| Completion Date | {date_completion} | {doc_name}, Page 1 |"
                )
            else:
                sections.append(
                    f"- **Owner**: {val_owner} [{doc_name}, Page 1]\n"
                    f"- **Contractor**: {val_contractor} [{doc_name}, Page 1]\n"
                    f"- **Effective Date**: {date_agreement} [{doc_name}, Page 1]\n"
                    f"- **Contract Sum**: {val_sum} [{doc_name}, Page 1]\n"
                    f"- **Completion Date**: {date_completion} [{doc_name}, Page 1]"
                )
                
            sections.append(
                "## Scope of Work\n"
                f"The contractor is retained for foundation grading, structural steel erection, and utility hookups [{doc_name}, Page 1].\n"
                f"Note: A handwritten margin note requires verification that the water line depth is at least 4 feet [{doc_name}, Page 1]."
            )
            
            penalty_info = (
                f"If BuildCraft Partners LLC fails to complete the project by the completion date, "
                f"they are subject to liquidated damages of {val_penalty} for each day of delay [{doc_name}, Page 1]."
            )
            
            if dedicated_penalty_sec:
                sections.append(f"## Penalties & Liabilities\n{penalty_info}")
            else:
                sections.append(f"## Delay Penalties\n{penalty_info}")
                
            sections.append(
                "## Governing Law & Disputes\n"
                f"Governed by Delaware law [{doc_name}, Page 1]. "
                f"Disputes must be resolved via binding arbitration in Wilmington, DE under AAA rules [{doc_name}, Page 1]."
            )
            
        elif is_eviction:
            sections.append(f"# Lease Notice Analysis: Rent Increase\n")
            
            if use_table:
                sections.append(
                    "| Entity | Details | Reference |\n"
                    "| :--- | :--- | :--- |\n"
                    f"| Landlord | {val_landlord} | {doc_name}, Page 1 |\n"
                    f"| Tenant | {val_tenant} | {doc_name}, Page 1 |\n"
                    f"| Notice Date | {date_notice} | {doc_name}, Page 1 |\n"
                    f"| Current Rent | {val_old_rent} | {doc_name}, Page 1 |\n"
                    f"| New Rent | {val_new_rent} | {doc_name}, Page 1 |\n"
                    f"| Effective Date | {date_rent_eff} | {doc_name}, Page 1 |"
                )
            else:
                sections.append(
                    f"- **Landlord**: {val_landlord} [{doc_name}, Page 1]\n"
                    f"- **Tenant**: {val_tenant} [{doc_name}, Page 1]\n"
                    f"- **Notice Date**: {date_notice} [{doc_name}, Page 1]\n"
                    f"- **Current Rent**: {val_old_rent} [{doc_name}, Page 1]\n"
                    f"- **New Rent**: {val_new_rent} [{doc_name}, Page 1]\n"
                    f"- **Rent Increase**: $350 (14.5% increase) [{doc_name}, Page 1]\n"
                    f"- **Effective Date**: {date_rent_eff} [{doc_name}, Page 1]"
                )
                
            sections.append(
                "## Operator Issues & Local Rent Control\n"
                f"The tenant has noted a concern regarding local rent control laws: 'Wait, isn't local rent control cap 10%? Check city municipal code Sec 402-A!' [{doc_name}, Page 1].\n"
                f"Additionally, the tenant spoke with Brenda, an agent for Vanguard, on 2023-05-18 who claimed the property is exempt due to post-2015 construction. This exemption needs verification [{doc_name}, Page 1]."
            )
            
        elif is_court:
            sections.append(f"# Case Fact Review: Deposition of Dr. Arthur Vance\n")
            sections.append(
                f"- **Court**: Superior Court of California, LA County [{doc_name}, Page 45]\n"
                f"- **Case Name**: {val_case} [{doc_name}, Page 45]\n"
                f"- **Deponent**: {val_deponent} [{doc_name}, Page 45]\n"
                f"- **Deposition Date**: {date_dep} [{doc_name}, Page 45]"
            )
            sections.append(
                "## Concrete Pour Inspection & Wall Failure\n"
                f"Dr. Vance testified that a pocket of moisture was found behind the secondary support column, likely due to clogged or missing weep holes [{doc_name}, Page 46].\n"
                f"A visual inspection would not have detected this accumulation (only minor surface cracks < 2mm) [{doc_name}, Page 46].\n"
                f"The final pour inspection was signed off by J. Mercer on September 4, 2020 [{doc_name}, Page 47].\n"
                f"Note: Operator scribble points out: 'J. Mercer was subcontractor's cousin. Check potential conflict of interest!' [{doc_name}, Page 47]."
            )
        else:
            sections.append(f"# Document Fact Summary\n")
            sections.append(f"Analyzed content from {doc_name}.\n")
            for i, chunk in enumerate(chunks[:3]):
                sections.append(f"### Point {i+1}\n{chunk.text} [{chunk.document_name}, Page {chunk.page_number}]")
                
    elif task_type == "memo":
        sections.append("MEMORANDUM\n")
        sections.append(
            f"TO: Legal Team\n"
            f"FROM: AI Assistant\n"
            f"DATE: {date_dep if is_court else (date_notice if is_eviction else date_agreement)}\n"
            f"SUBJECT: Legal Analysis & Grounded Review of {doc_name}\n"
        )
        sections.append(
            "## Executive Summary\n"
            f"This memorandum analyzes the key clauses and issues extracted from {doc_name}. The details are grounded in the source documents."
        )
        if is_construction:
            sections.append(
                "## Contract Details\n"
                f"The agreement signed on {date_agreement} between {val_owner} and {val_contractor} governs construction services valued at {val_sum} [{doc_name}, Page 1].\n"
                "## Identified Risks\n"
                f"1. **Delay Penalties**: Liquidated damages of {val_penalty} accumulate daily after the completion deadline of {date_completion} [{doc_name}, Page 1].\n"
                f"2. **Water Depth**: Handwritten annotations suggest verifying water line depth meets a 4-foot minimum [{doc_name}, Page 1]."
            )
        elif is_eviction:
            sections.append(
                "## Notice of Rent Adjustment\n"
                f"{val_landlord} notified tenant {val_tenant} of a rent increase to {val_new_rent} (up 14.5%) starting {date_rent_eff} [{doc_name}, Page 1].\n"
                "## Key Action Items\n"
                "1. Verify municipal code Section 402-A regarding the 10% rent cap.\n"
                "2. Perform building permit check to verify post-2015 exemption claims."
            )
        else:
            sections.append(f"Details extracted: {len(chunks)} chunks analysed.")
            
    elif task_type == "checklist":
        sections.append(f"# Document Action Checklist: {doc_name}\n")
        if is_construction:
            sections.append(
                f"- [ ] Verify legal entities for {val_owner} and {val_contractor} [{doc_name}, Page 1]\n"
                f"- [ ] Confirm water line depth is at least 4 feet as requested in R.J.'s margin note [{doc_name}, Page 1]\n"
                f"- [ ] Verify completion schedule and extension amendment dated 05/12/22 [{doc_name}, Page 1]\n"
                f"- [ ] Audit milestones payments against the 5% retention fee requirement [{doc_name}, Page 1]\n"
                f"- [ ] Review Wilmington AAA arbitration clauses with counsel [{doc_name}, Page 1]"
            )
        elif is_eviction:
            sections.append(
                f"- [ ] Check Springfield Municipal Rent Control Cap (Sec 402-A) limit [{doc_name}, Page 1]\n"
                f"- [ ] Query building department for post-2015 construction date of 742 Evergreen Terrace [{doc_name}, Page 1]\n"
                f"- [ ] Advise {val_tenant} on response deadline of June 30, 2023 [{doc_name}, Page 1]"
            )
        elif is_court:
            sections.append(
                f"- [ ] Cross-examine subcontractor regarding J. Mercer's sign-off relationship [{doc_name}, Page 47]\n"
                f"- [ ] Subpoena concrete pour inspection records from September 4, 2020 [{doc_name}, Page 47]\n"
                f"- [ ] Retain engineering firm to run ground-penetrating radar on secondary column weep holes [{doc_name}, Page 46]"
            )
        else:
            sections.append("- [ ] Audit extracted source documents.")
            
    # Combine sections
    result_body = "\n\n".join(sections)
    
    if no_intro:
        return result_body.strip()
    else:
        return f"{intro_txt}\n\n{result_body}"
