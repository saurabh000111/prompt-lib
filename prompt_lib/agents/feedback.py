import json
import logging
from prompt_lib.models import PromptCreateInput, StructuredRequirement
from prompt_lib.config import settings
from prompt_lib.embeddings.engine import get_embedding

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

logger = logging.getLogger(__name__)

FEEDBACK_SYS_PROMPT = """You are a prompt librarian. Given a successful requirement and the prompt that was used, create a GENERIC, reusable prompt template that can be stored in the library for future use.
Remove project-specific details but keep the structure, best practices, and constraints that made it work.

Respond ONLY with a valid JSON object matching this structure:
{
  "title": "Short descriptive title",
  "prompt": "The generalized, reusable prompt text",
  "use_case": "Description of when this prompt should be used",
  "tags": ["relevant", "tags"],
  "domain": "one of: frontend, backend, fullstack, auth, database, devops, testing, mobile, other",
  "complexity": "low, medium, or high",
  "constraints": ["generalized constraints to remember"]
}
"""

class FeedbackAgent:
    def __init__(self):
        self.use_llm = settings.llm_provider == "openai" and bool(settings.openai_api_key)
        self.client = OpenAI(api_key=settings.openai_api_key) if self.use_llm and OpenAI else None

    def create_prompt_from_success(self, req: StructuredRequirement, used_prompt: str, notes: str = None) -> PromptCreateInput:
        if self.use_llm and self.client:
            try:
                user_msg = f"""
## Successfully Implemented Requirement
Intent: {req.intent}
Domain: {req.domain}
Tags: {', '.join(req.tags)}
"""
                if notes:
                    user_msg += f"\n## Implementation Notes\n{notes}"
                    
                user_msg += f"\n## Prompt Used\n{used_prompt}"

                response = self.client.chat.completions.create(
                    model=settings.llm_model,
                    messages=[
                        {"role": "system", "content": FEEDBACK_SYS_PROMPT},
                        {"role": "user", "content": user_msg}
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.3
                )
                
                content = response.choices[0].message.content
                parsed = json.loads(content)
                return PromptCreateInput(**parsed)
            except Exception as e:
                logger.warning(f"LLM feedback generation failed, falling back to offline: {e}")
                
        # Fallback offline generation
        return PromptCreateInput(
            title=req.summary[:80],
            prompt=used_prompt,
            use_case=req.intent,
            tags=req.tags,
            domain=req.domain,
            complexity=req.complexity,
            constraints=req.constraints
        )
