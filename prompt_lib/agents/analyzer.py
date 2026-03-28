import json
import logging
from typing import Optional
from prompt_lib.models import StructuredRequirement
from prompt_lib.config import settings
from prompt_lib.embeddings.engine import get_embedding

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

logger = logging.getLogger(__name__)

# System prompt for LLM-based requirement analysis
ANALYZER_SYS_PROMPT = """You are a requirement analyzer. Given a feature description, extract structured information.
Respond ONLY with a valid JSON object matching this structure:
{
  "intent": "Brief description of what needs to be built (1-2 sentences)",
  "domain": "One of: frontend, backend, fullstack, auth, database, devops, testing, mobile, other",
  "tags": ["array", "of", "relevant", "technology", "and", "feature", "tags"],
  "complexity": "One of: low, medium, high",
  "constraints": ["array of specific constraints mentioned"],
  "summary": "One-line summary"
}
Keep tags lowercase and prioritize specific technologies (react, fastapi, oauth).
"""

class RequirementAnalyzer:
    def __init__(self):
        self.use_llm = settings.llm_provider == "openai" and bool(settings.openai_api_key)
        self.client = OpenAI(api_key=settings.openai_api_key) if self.use_llm and OpenAI else None

    def analyze(self, raw_requirement: str) -> StructuredRequirement:
        logger.info(f"Analyzing requirement: {raw_requirement[:50]}...")
        
        if self.use_llm and self.client:
            try:
                response = self.client.chat.completions.create(
                    model=settings.llm_model,
                    messages=[
                        {"role": "system", "content": ANALYZER_SYS_PROMPT},
                        {"role": "user", "content": raw_requirement}
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.3
                )
                
                content = response.choices[0].message.content
                parsed = json.loads(content)
                return StructuredRequirement(**parsed)
            except Exception as e:
                logger.warning(f"LLM analysis failed, falling back to offline mode: {e}")
                
        # Fallback offline analysis
        return self._offline_analysis(raw_requirement)

    def _offline_analysis(self, text: str) -> StructuredRequirement:
        lower = text.lower()
        tags = []
        
        # Keyword mappings
        tag_map = {
            "react": ["react", "component", "jsx", "tsx", "hook"],
            "api": ["api", "endpoint", "rest", "restful", "fastapi"],
            "crud": ["crud"],
            "auth": ["auth", "login", "register", "signup", "sign-in", "jwt", "session"],
            "oauth": ["oauth", "google", "github", "social login", "social-login"],
            "database": ["database", "db", "sql", "migration", "schema", "postgres", "sqlite"],
            "frontend": ["ui", "page", "layout", "responsive", "css", "html"],
            "backend": ["server", "middleware", "route", "controller", "python", "node"],
            "testing": ["test", "unit test", "pytest", "jest", "coverage"],
        }
        
        for root_tag, kw_list in tag_map.items():
            if any(kw in lower for kw in kw_list):
                if root_tag not in tags:
                    tags.append(root_tag)

        # Direct exact word extraction
        direct_keywords = [
            "python", "javascript", "typescript", "java", "go",
            "fastapi", "django", "flask", "springboot", "express",
            "react", "vue", "angular", "nextjs", "tailwind",
            "docker", "kubernetes", "aws", "gcp", "azure",
            "redis", "postgres", "mongodb", "mysql", "sqlite",
            "websocket", "graphql", "rest", "oauth", "jwt", "csv", "pdf"
        ]
        
        words = lower.replace(',', ' ').replace('.', ' ').split()
        for kw in direct_keywords:
            if kw in words and kw not in tags:
                tags.append(kw)

        # Determine domain
        domain = "other"
        has_auth = any(t in tags for t in ["auth", "oauth", "jwt"])
        has_frontend = any(t in tags for t in ["frontend", "react", "vue"])
        has_backend = any(t in tags for t in ["backend", "api", "fastapi", "django"])
        
        if has_auth:
            domain = "auth"
        elif has_frontend and has_backend:
            domain = "fullstack"
        elif has_frontend:
            domain = "frontend"
        elif has_backend:
            domain = "backend"
        elif "database" in tags:
            domain = "database"
        elif "testing" in tags:
            domain = "testing"

        # Complexity heuristic
        complexity = "medium"
        word_count = len(words)
        if word_count < 15 and len(tags) <= 2:
            complexity = "low"
        elif word_count > 60 or len(tags) >= 5:
            complexity = "high"

        return StructuredRequirement(
            intent=text[:200],
            domain=domain,
            tags=tags if tags else ["general"],
            complexity=complexity,
            constraints=[],
            summary=text[:100]
        )
