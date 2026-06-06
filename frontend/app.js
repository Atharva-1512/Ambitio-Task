// API Configuration
const API_BASE = window.location.origin;

// State Management
let documents = [];
let selectedDocIds = [];
let currentDraft = null;
let currentEvidence = [];
let learnedRules = [];
let isEditing = false;
let activeDocument = null; // Document for details modal

// DOM Elements
const uploadZone = document.getElementById('upload-zone');
const fileInput = document.getElementById('file-input');
const uploadBtn = document.getElementById('upload-btn');
const documentList = document.getElementById('document-list');
const docCount = document.getElementById('doc-count');
const contextSelector = document.getElementById('context-selector');
const taskTypeSelect = document.getElementById('task-type');
const customInstructionsInput = document.getElementById('custom-instructions');
const generateBtn = document.getElementById('generate-btn');
const apiStatus = document.getElementById('api-status');

const draftViewer = document.getElementById('draft-viewer');
const draftEditor = document.getElementById('draft-editor');
const draftEditorWrapper = document.getElementById('draft-editor-wrapper');
const draftDisplayContainer = document.getElementById('draft-display-container');
const editModeBtn = document.getElementById('edit-mode-btn');
const cancelEditBtn = document.getElementById('cancel-edit-btn');
const submitEditsBtn = document.getElementById('submit-edits-btn');

const evidenceList = document.getElementById('evidence-list');
const evidenceCount = document.getElementById('evidence-count');

const rulesList = document.getElementById('rules-list');

// Document Details Modal Elements
const docModal = document.getElementById('doc-modal');
const modalCloseBtn = document.getElementById('modal-close-btn');
const modalOverlay = document.getElementById('modal-overlay');
const modalDocTitle = document.getElementById('modal-doc-title');
const modalMetadataGrid = document.getElementById('modal-metadata-grid');
const modalOcrText = document.getElementById('modal-ocr-text');
const tabButtons = document.querySelectorAll('.tab-btn');
const tabContents = document.querySelectorAll('.tab-content');

// Toast Notification
const toast = document.getElementById('toast');

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    checkBackendStatus();
    fetchDocuments();
    fetchRules();
    setupEventListeners();
});

// Helper: Show Toast
function showToast(message, type = 'success') {
    toast.textContent = message;
    toast.className = `toast ${type}`;
    toast.classList.remove('hidden');
    
    setTimeout(() => {
        toast.classList.add('hidden');
    }, 4000);
}

// Check if Backend is Running & Check API Mode
async function checkBackendStatus() {
    try {
        const res = await fetch(`${API_BASE}/api/documents`);
        if (res.ok) {
            apiStatus.innerHTML = `Active (Connected)`;
            apiStatus.parentNode.querySelector('.status-pulse').style.backgroundColor = '#10b981';
        } else {
            throw new Error();
        }
    } catch (e) {
        apiStatus.innerHTML = `Offline`;
        apiStatus.parentNode.querySelector('.status-pulse').style.backgroundColor = '#ef4444';
        showToast('Cannot connect to backend server. Make sure FastAPI is running.', 'error');
    }
}

// Fetch Documents from Database
async function fetchDocuments() {
    try {
        const res = await fetch(`${API_BASE}/api/documents`);
        if (!res.ok) throw new Error('Failed to fetch documents.');
        documents = await res.json();
        
        renderDocuments();
        renderContextSelector();
    } catch (e) {
        console.error(e);
        showToast('Error loading documents.', 'error');
    }
}

// Fetch Learned Rules
async function fetchRules() {
    try {
        const res = await fetch(`${API_BASE}/api/rules`);
        if (!res.ok) throw new Error('Failed to fetch rules.');
        learnedRules = await res.json();
        renderRules();
    } catch (e) {
        console.error(e);
    }
}

// Render Document Library Sidebar
function renderDocuments() {
    if (documents.length === 0) {
        documentList.innerHTML = `
            <div class="empty-state">
                <p>No documents uploaded yet.</p>
            </div>
        `;
        docCount.textContent = '0 files';
        return;
    }
    
    docCount.textContent = `${documents.length} file${documents.length > 1 ? 's' : ''}`;
    
    documentList.innerHTML = documents.map(doc => {
        const hasAnnotations = doc.structured_data.handwritten_annotations && doc.structured_data.handwritten_annotations.length > 0;
        const metaDetail = hasAnnotations ? 'Handwritten annotations extracted' : doc.file_type;
        
        return `
            <div class="doc-card" data-id="${doc.id}">
                <div class="doc-info">
                    <span class="doc-icon">${doc.file_type.includes('Image') ? '🖼️' : '📄'}</span>
                    <div class="doc-details">
                        <span class="doc-name" title="${doc.name}">${doc.name}</span>
                        <span class="doc-meta">${metaDetail}</span>
                    </div>
                </div>
                <span class="doc-status-badge status-${doc.status}">${doc.status}</span>
            </div>
        `;
    }).join('');
    
    // Bind click events to open preview modal
    document.querySelectorAll('.doc-card').forEach(card => {
        card.addEventListener('click', () => {
            const docId = card.getAttribute('data-id');
            const doc = documents.find(d => d.id === docId);
            if (doc) openDocPreviewModal(doc);
        });
    });
}

// Render Context Selector Checkboxes
function renderContextSelector() {
    if (documents.length === 0) {
        contextSelector.innerHTML = '<p class="text-muted" style="font-size: 12px;">No documents available. Upload files to start.</p>';
        return;
    }
    
    contextSelector.innerHTML = documents.map(doc => {
        const isChecked = selectedDocIds.includes(doc.id) ? 'checked' : '';
        const checkedClass = isChecked ? 'checked' : '';
        return `
            <label class="context-checkbox-label ${checkedClass}" data-id="${doc.id}">
                <input type="checkbox" data-id="${doc.id}" ${isChecked}>
                <span>${doc.name}</span>
            </label>
        `;
    }).join('');
    
    // Bind click listeners
    contextSelector.querySelectorAll('input[type="checkbox"]').forEach(cb => {
        cb.addEventListener('change', (e) => {
            const id = e.target.getAttribute('data-id');
            const label = e.target.parentNode;
            if (e.target.checked) {
                if (!selectedDocIds.includes(id)) selectedDocIds.push(id);
                label.classList.add('checked');
            } else {
                selectedDocIds = selectedDocIds.filter(x => x !== id);
                label.classList.remove('checked');
            }
        });
    });
}

// Render Learned Rules
function renderRules() {
    if (learnedRules.length === 0) {
        rulesList.innerHTML = `
            <div class="empty-state">
                <p>No rules learned yet. Submit edits on a generated draft to populate this list.</p>
            </div>
        `;
        return;
    }
    
    rulesList.innerHTML = learnedRules.map(rule => {
        const activeChecked = rule.is_active ? 'checked' : '';
        const taskTag = rule.task_type.replace('_', ' ');
        return `
            <div class="rule-card" data-id="${rule.id}">
                <div class="rule-card-header">
                    <span class="rule-task-tag">${taskTag}</span>
                    <label class="rule-switch">
                        <input type="checkbox" class="toggle-rule-btn" data-id="${rule.id}" ${activeChecked}>
                        <span>Active</span>
                    </label>
                </div>
                <div class="rule-body">${escapeHTML(rule.rule_text)}</div>
                <div class="rule-explanation">Reason: ${escapeHTML(rule.explanation)}</div>
                <div class="rule-actions">
                    <button class="btn-delete-rule" data-id="${rule.id}">Delete rule</button>
                </div>
            </div>
        `;
    }).join('');
    
    // Bind click events for toggling and deleting rules
    rulesList.querySelectorAll('.toggle-rule-btn').forEach(btn => {
        btn.addEventListener('change', async (e) => {
            const ruleId = e.target.getAttribute('data-id');
            const isActive = e.target.checked;
            await toggleRule(ruleId, isActive);
        });
    });
    
    rulesList.querySelectorAll('.btn-delete-rule').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            const ruleId = e.target.getAttribute('data-id');
            await deleteRule(ruleId);
        });
    });
}

// Toggle Rule Action
async function toggleRule(ruleId, isActive) {
    try {
        const res = await fetch(`${API_BASE}/api/rules/${ruleId}/toggle`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ is_active: isActive })
        });
        if (!res.ok) throw new Error('Toggle failed');
        showToast(`Rule status updated.`);
        fetchRules(); // Refresh rules state
    } catch (e) {
        showToast('Error toggling rule.', 'error');
    }
}

// Delete Rule Action
async function deleteRule(ruleId) {
    try {
        const res = await fetch(`${API_BASE}/api/rules/${ruleId}`, {
            method: 'DELETE'
        });
        if (!res.ok) throw new Error('Delete failed');
        showToast('Learned rule deleted successfully.');
        fetchRules();
    } catch (e) {
        showToast('Error deleting rule.', 'error');
    }
}

// Setup Event Listeners
function setupEventListeners() {
    // File upload triggers
    uploadZone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileSelect);
    
    // Drag & Drop
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('dragging');
    });
    uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('dragging'));
    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('dragging');
        if (e.dataTransfer.files.length > 0) {
            uploadFiles(e.dataTransfer.files);
        }
    });

    // Generate Draft
    generateBtn.addEventListener('click', handleGenerateDraft);

    // Edit Mode Toggle Buttons
    editModeBtn.addEventListener('click', () => {
        if (!currentDraft) {
            showToast('Generate a draft first.', 'warning');
            return;
        }
        enterEditMode();
    });
    
    cancelEditBtn.addEventListener('click', () => {
        exitEditMode();
    });
    
    submitEditsBtn.addEventListener('click', handleSubmitEdits);
    
    // Modal Actions
    modalCloseBtn.addEventListener('click', closeDocPreviewModal);
    modalOverlay.addEventListener('click', closeDocPreviewModal);
    
    // Modal Tabs
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            tabButtons.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            const tabId = btn.getAttribute('data-tab');
            document.getElementById(tabId).classList.add('active');
        });
    });
}

// Handle File Select Action
function handleFileSelect(e) {
    if (e.target.files.length > 0) {
        uploadFiles(e.target.files);
    }
}

// Upload Files to Backend
async function uploadFiles(fileList) {
    for (let file of fileList) {
        const formData = new FormData();
        formData.append('file', file);
        
        showToast(`Ingesting ${file.name}...`, 'success');
        
        try {
            const res = await fetch(`${API_BASE}/api/documents/upload`, {
                method: 'POST',
                body: formData
            });
            
            if (!res.ok) throw new Error('Upload failed');
            const doc = await res.json();
            
            showToast(`Document ${doc.name} ingested & chunked successfully!`);
            
            // Auto-check the document in context selector
            if (!selectedDocIds.includes(doc.id)) {
                selectedDocIds.push(doc.id);
            }
            
            await fetchDocuments();
        } catch (e) {
            showToast(`Failed to parse ${file.name}.`, 'error');
            console.error(e);
        }
    }
}

// Handle Draft Generation Action
async function handleGenerateDraft() {
    if (selectedDocIds.length === 0) {
        showToast('Select at least one context document.', 'warning');
        return;
    }
    
    // Show spinner
    generateBtn.disabled = true;
    generateBtn.querySelector('.spinner').classList.remove('hidden');
    generateBtn.querySelector('.btn-text').textContent = 'Processing Context & Generating...';
    
    const requestPayload = {
        document_ids: selectedDocIds,
        task_type: taskTypeSelect.value,
        custom_instructions: customInstructionsInput.value || null
    };
    
    try {
        const res = await fetch(`${API_BASE}/api/draft`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestPayload)
        });
        
        if (!res.ok) throw new Error('Drafting failed');
        const data = await res.json();
        
        currentDraft = data.draft_text;
        currentEvidence = data.evidence;
        
        renderDraftViewer(data.draft_text);
        renderEvidence(data.evidence);
        
        showToast('Grounded draft generated successfully.');
        
        // Ensure edit button is visible
        editModeBtn.classList.remove('hidden');
        
    } catch (e) {
        console.error(e);
        showToast('Error generating grounded draft.', 'error');
    } finally {
        generateBtn.disabled = false;
        generateBtn.querySelector('.spinner').classList.add('hidden');
        generateBtn.querySelector('.btn-text').textContent = 'Generate Grounded Draft';
    }
}

// Render Draft Content with Interactive Citations
function renderDraftViewer(text) {
    // Format Markdown tables and paragraphs
    let html = text;
    
    // Heuristic markdown compiler for tables and headers
    html = html.replace(/# (.*?)\n/g, '<h1>$1</h1>');
    html = html.replace(/## (.*?)\n/g, '<h2>$1</h2>');
    html = html.replace(/### (.*?)\n/g, '<h3>$1</h3>');
    
    // Inline bolding
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Parse tables
    const lines = html.split('\n');
    let inTable = false;
    let tableHtml = '';
    
    for (let i = 0; i < lines.length; i++) {
        const line = lines[i].trim();
        if (line.startsWith('|') && line.endsWith('|')) {
            // Is it a divider line? | --- | --- |
            if (line.includes('---')) {
                continue;
            }
            
            const cols = line.split('|').map(x => x.trim()).filter((x, index, arr) => index > 0 && index < arr.length - 1);
            const tag = !inTable ? 'th' : 'td';
            
            if (!inTable) {
                inTable = true;
                tableHtml += '<table><thead><tr>';
                cols.forEach(c => tableHtml += `<th>${c}</th>`);
                tableHtml += '</tr></thead><tbody>';
            } else {
                tableHtml += '<tr>';
                cols.forEach(c => tableHtml += `<td>${c}</td>`);
                tableHtml += '</tr>';
            }
            
            lines[i] = ''; // clear line
        } else {
            if (inTable) {
                inTable = false;
                tableHtml += '</tbody></table>';
                lines[i] = tableHtml + '\n' + lines[i];
                tableHtml = '';
            }
        }
    }
    html = lines.join('\n');

    // Parse Citations [Filename, Page X] and replace with interactive badge
    // Match something like [Filename.pdf, Page 1] or [Filename, Page 12] or [doc-xxxx, Page X]
    const citationRegex = /\[([^\]]+?),\s*Page\s*(\d+)\]/g;
    html = html.replace(citationRegex, (match, docName, pageNum) => {
        return `<span class="citation-tag" data-doc="${docName.trim()}" data-page="${pageNum}">${match}</span>`;
    });
    
    draftViewer.innerHTML = html;
    
    // Add event listeners to citation tags to link to evidence list
    draftViewer.querySelectorAll('.citation-tag').forEach(tag => {
        tag.addEventListener('click', (e) => {
            const doc = tag.getAttribute('data-doc').toLowerCase();
            const page = tag.getAttribute('data-page');
            
            highlightEvidenceCard(doc, page);
        });
    });
}

// Highlight and Scroll to Corresponding RAG Evidence Card
function highlightEvidenceCard(docSubstr, pageNum) {
    // Find all cards matching the document name substring and page number
    const cards = document.querySelectorAll('.evidence-card');
    let firstMatch = null;
    
    cards.forEach(card => {
        const cardDoc = card.getAttribute('data-doc').toLowerCase();
        const cardPage = card.getAttribute('data-page');
        
        if (cardDoc.includes(docSubstr) || docSubstr.includes(cardDoc)) {
            if (cardPage === pageNum) {
                card.classList.add('highlighted');
                if (!firstMatch) firstMatch = card;
            } else {
                card.classList.remove('highlighted');
            }
        } else {
            card.classList.remove('highlighted');
        }
    });
    
    // Clear highlight after 3 seconds
    setTimeout(() => {
        cards.forEach(card => card.classList.remove('highlighted'));
    }, 4000);
    
    if (firstMatch) {
        firstMatch.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        showToast(`Linked to source evidence passage.`);
    } else {
        showToast(`No exact source card matched for ${docSubstr} (Page ${pageNum}).`, 'warning');
    }
}

// Render Retrieved Evidence Chunks
function renderEvidence(chunks) {
    if (chunks.length === 0) {
        evidenceList.innerHTML = `
            <div class="empty-state">
                <p>No evidence retrieved.</p>
            </div>
        `;
        evidenceCount.textContent = '0 sources';
        return;
    }
    
    evidenceCount.textContent = `${chunks.length} passage${chunks.length > 1 ? 's' : ''}`;
    
    evidenceList.innerHTML = chunks.map(chunk => {
        const scorePct = chunk.score ? `${(chunk.score * 100).toFixed(0)}% match` : 'Matched';
        return `
            <div class="evidence-card" data-doc="${chunk.document_name}" data-page="${chunk.page_number}">
                <div class="evidence-header">
                    <span class="evidence-source-tag">${chunk.document_name} (Page ${chunk.page_number})</span>
                    <span class="evidence-score">${scorePct}</span>
                </div>
                <div class="evidence-text">${escapeHTML(chunk.text)}</div>
            </div>
        `;
    }).join('');
}

// Enter Draft Edit Mode
function enterEditMode() {
    isEditing = true;
    draftViewer.classList.add('hidden');
    draftEditorWrapper.classList.remove('hidden');
    draftEditor.value = currentDraft;
    editModeBtn.classList.add('hidden');
}

// Exit Draft Edit Mode
function exitEditMode() {
    isEditing = false;
    draftViewer.classList.remove('hidden');
    draftEditorWrapper.classList.add('hidden');
    editModeBtn.classList.remove('hidden');
}

// Submit Edits and Extract Feedback
async function handleSubmitEdits() {
    const editedText = draftEditor.value;
    
    if (editedText.trim() === currentDraft.trim()) {
        showToast('No edits were made to the draft.', 'warning');
        exitEditMode();
        return;
    }
    
    submitEditsBtn.disabled = true;
    submitEditsBtn.textContent = 'Analyzing Diff & Extracting Rules...';
    
    const payload = {
        document_ids: selectedDocIds,
        task_type: taskTypeSelect.value,
        original_draft: currentDraft,
        edited_draft: editedText
    };
    
    try {
        const res = await fetch(`${API_BASE}/api/edits`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        if (!res.ok) throw new Error('Edits submission failed');
        const rule = await res.json();
        
        // Apply edit local representation
        currentDraft = editedText;
        renderDraftViewer(editedText);
        
        showToast(`Success! Extracted rule: "${rule.rule_text}"`, 'success');
        
        await fetchRules(); // Refresh feedback rules list
        exitEditMode();
    } catch (e) {
        console.error(e);
        showToast('Error capturing operator edits.', 'error');
    } finally {
        submitEditsBtn.disabled = false;
        submitEditsBtn.textContent = 'Submit Edits & Retrain Loop';
    }
}

// Open Document Preview Modal (Metadata & Raw Text Viewer)
function openDocPreviewModal(doc) {
    activeDocument = doc;
    modalDocTitle.textContent = doc.name;
    
    // Tab 1: Render key-value metadata
    let metadataHtml = '';
    const keys = Object.keys(doc.structured_data);
    
    if (keys.length === 0) {
        metadataHtml = '<p class="text-muted">No key fields extracted.</p>';
    } else {
        keys.forEach(k => {
            let val = doc.structured_data[k];
            if (Array.isArray(val)) {
                val = `<ul>${val.map(x => `<li>${escapeHTML(String(x))}</li>`).join('')}</ul>`;
            } else if (typeof val === 'object' && val !== null) {
                val = `<pre style="font-size: 11px; margin: 0;">${escapeHTML(JSON.stringify(val, null, 2))}</pre>`;
            } else {
                val = escapeHTML(String(val));
            }
            
            // Format key text nicely (replace underscores with spaces)
            const cleanKey = k.replace(/_/g, ' ');
            metadataHtml += `
                <div class="metadata-key">${cleanKey}</div>
                <div class="metadata-value">${val}</div>
            `;
        });
    }
    modalMetadataGrid.innerHTML = metadataHtml;
    
    // Tab 2: Render Raw OCR Text
    modalOcrText.textContent = doc.raw_text || '[Empty Text]';
    
    // Reset tabs to default (Key Fields tab active)
    tabButtons.forEach(b => b.classList.remove('active'));
    tabContents.forEach(c => c.classList.remove('active'));
    
    tabButtons[0].classList.add('active');
    tabContents[0].classList.add('active');
    
    // Show Modal
    docModal.classList.remove('hidden');
}

// Close Document Preview Modal
function closeDocPreviewModal() {
    docModal.classList.add('hidden');
    activeDocument = null;
}

// Helper: Escape HTML string to avoid injection
function escapeHTML(str) {
    if (!str) return '';
    return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}
