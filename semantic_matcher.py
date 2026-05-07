from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# Load the embedding model (it will download a small ~130MB model the first time you run it)
print("Loading BGE Embedding Model...")
model = SentenceTransformer('BAAI/bge-small-en-v1.5')

def check_semantic_similarity(tender_requirement: str, bidder_evidence: str):
    """
    Evaluates fuzzy criteria like 'projects of similar nature' using cosine similarity.
    """
    # 1. Generate embeddings (convert text strings into lists of numbers)
    req_embedding = model.encode([tender_requirement])
    evid_embedding = model.encode([bidder_evidence])
    
    # 2. Calculate Cosine Similarity (Score from 0.0 to 1.0)
    similarity_score = cosine_similarity(req_embedding, evid_embedding)[0][0]
    
    # 3. Determine if it passes the threshold
    # In a real scenario, this threshold (e.g., 0.75) is tunable per tender
    is_match = bool(similarity_score >= 0.75)
    
    return float(similarity_score), is_match

# Let's test it immediately!
if __name__ == "__main__":
    tender_req = "CCTV Surveillance System Installation"
    
    # Example A: Should logically match even though the words are different
    bidder_proj_1 = "Installed IP security cameras and DVR at Delhi Base"
    
    # Example B: Should completely fail
    bidder_proj_2 = "Catered food and logistics for 500 personnel"
    
    score1, pass1 = check_semantic_similarity(tender_req, bidder_proj_1)
    score2, pass2 = check_semantic_similarity(tender_req, bidder_proj_2)
    
    print("\n--- SEMANTIC MATCHING RESULTS ---")
    print(f"Requirement: '{tender_req}'")
    print(f"Evidence 1: '{bidder_proj_1}' -> Score: {score1:.2f} -> {'✅ PASS' if pass1 else '❌ FAIL'}")
    print(f"Evidence 2: '{bidder_proj_2}' -> Score: {score2:.2f} -> {'✅ PASS' if pass2 else '❌ FAIL'}")