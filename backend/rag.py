import os
import numpy as np
import google.generativeai as genai
from typing import List, Dict, Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from backend.models import Chunk
from backend.database import CHUNKS

# Setup Gemini Embeddings if available
api_key = os.environ.get("GEMINI_API_KEY")
EMBEDDING_MODEL = "models/text-embedding-004"

# In-memory cache for embeddings
# Maps chunk_id -> list of floats (embedding)
EMBEDDING_CACHE: Dict[str, List[float]] = {}

def get_gemini_embedding(text: str) -> List[float]:
    """Generates an embedding for the given text using Gemini API."""
    if not api_key:
        raise ValueError("Gemini API key not configured.")
    
    response = genai.embed_content(
        model=EMBEDDING_MODEL,
        content=text,
        task_type="retrieval_document"
    )
    return response['embedding']

def get_gemini_query_embedding(text: str) -> List[float]:
    """Generates a query embedding for the given text using Gemini API."""
    if not api_key:
        raise ValueError("Gemini API key not configured.")
    
    response = genai.embed_content(
        model=EMBEDDING_MODEL,
        content=text,
        task_type="retrieval_query"
    )
    return response['embedding']

def retrieve_evidence(query: str, document_ids: List[str], top_k: int = 5) -> List[Chunk]:
    """
    Retrieves the top-k chunks relevant to the query from the selected documents.
    If Gemini API key is present, uses vector embeddings.
    Otherwise, falls back to TF-IDF cosine similarity.
    """
    # Filter chunks belonging to the selected documents
    selected_chunks = [c for c in CHUNKS if c.document_id in document_ids]
    if not selected_chunks:
        return []
        
    # Heuristic: If top_k is larger than available chunks, return all
    actual_top_k = min(top_k, len(selected_chunks))
    
    # 1. Gemini Embedding Retrieval
    if api_key:
        try:
            # Get query embedding
            query_vector = np.array(get_gemini_query_embedding(query)).reshape(1, -1)
            
            # Fetch or generate chunk embeddings
            chunk_vectors = []
            for chunk in selected_chunks:
                if chunk.id not in EMBEDDING_CACHE:
                    # Rate limiting safety: fetch embedding and cache it
                    EMBEDDING_CACHE[chunk.id] = get_gemini_embedding(chunk.text)
                chunk_vectors.append(EMBEDDING_CACHE[chunk.id])
            
            chunk_vectors = np.array(chunk_vectors)
            
            # Compute Cosine Similarity
            # Both query_vector and chunk_vectors are normalized, or we compute standard cosine
            dot_product = np.dot(chunk_vectors, query_vector.T).squeeze()
            if len(selected_chunks) == 1:
                scores = [float(dot_product)]
            else:
                scores = [float(s) for s in dot_product]
                
            # Zip and sort
            for chunk, score in zip(selected_chunks, scores):
                chunk.score = float(score)
                
            sorted_chunks = sorted(selected_chunks, key=lambda x: x.score or 0.0, reverse=True)
            return sorted_chunks[:actual_top_k]
            
        except Exception as e:
            print(f"Gemini embedding retrieval failed, falling back to TF-IDF: {e}")
            # Fall through to TF-IDF if API errors occur

    # 2. Local TF-IDF Retrieval Fallback
    try:
        corpus = [c.text for c in selected_chunks]
        
        # Fit TF-IDF on selected chunks
        vectorizer = TfidfVectorizer(stop_words='english')
        tfidf_matrix = vectorizer.fit_transform(corpus)
        
        # Transform the query
        query_vector = vectorizer.transform([query])
        
        # Compute cosine similarity
        similarities = cosine_similarity(query_vector, tfidf_matrix).flatten()
        
        for chunk, score in zip(selected_chunks, similarities):
            chunk.score = float(score)
            
        sorted_chunks = sorted(selected_chunks, key=lambda x: x.score or 0.0, reverse=True)
        return sorted_chunks[:actual_top_k]
        
    except Exception as e:
        print(f"TF-IDF retrieval failed: {e}")
        # Simplest fallback: return first actual_top_k chunks with score 0
        for chunk in selected_chunks:
            chunk.score = 0.0
        return selected_chunks[:actual_top_k]
