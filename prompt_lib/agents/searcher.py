import numpy as np
from typing import List
from prompt_lib.models import StructuredRequirement, SearchResult, PromptEntry
from prompt_lib.db.repository import PromptRepository
from prompt_lib.embeddings.engine import get_embedding

class PromptSearcher:
    def __init__(self, repo: PromptRepository):
        self.repo = repo

    def search(self, requirement: StructuredRequirement, limit: int = 5) -> List[SearchResult]:
        all_prompts = self.repo.get_all()
        if not all_prompts:
            return []

        # Get the embedding for the requirement intent
        req_embedding = get_embedding(requirement.intent)
        results = []

        for prompt in all_prompts:
            score, matched_tags = self._calculate_score(prompt, requirement, req_embedding)
            if score > 0:
                results.append(SearchResult(prompt=prompt, score=score, matched_tags=matched_tags))

        # Sort descending and take top N
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:limit]

    def _calculate_score(self, prompt: PromptEntry, req: StructuredRequirement, req_embedding: List[float]) -> tuple[float, List[str]]:
        # 1. Semantic Similarity (50%)
        semantic_score = 0.0
        if req_embedding and prompt.embedding:
            # Cosine similarity
            a = np.array(req_embedding)
            b = np.array(prompt.embedding)
            norm_a = np.linalg.norm(a)
            norm_b = np.linalg.norm(b)
            if norm_a != 0 and norm_b != 0:
                # scale from [-1, 1] to [0, 1]
                semantic_score = (np.dot(a, b) / (norm_a * norm_b) + 1) / 2

        # 2. Tag overlap (30%)
        req_tags = set(t.lower() for t in req.tags)
        prompt_tags = set(t.lower() for t in prompt.tags)
        matched = list(req_tags.intersection(prompt_tags))
        tag_score = len(matched) / len(req_tags) if req_tags else 0.0

        # 3. Success rate (10%)
        success_score = prompt.success_rate if prompt.usage_count > 0 else 0.5 

        # 4. Domain match (10%)
        domain_score = 1.0 if prompt.domain == req.domain else 0.0

        # Total Weighted Score
        score = (semantic_score * 0.5) + (tag_score * 0.3) + (success_score * 0.1) + (domain_score * 0.1)
        
        return score, matched
