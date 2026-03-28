import logging
from prompt_lib.models import PromptEntry, StructuredRequirement
from prompt_lib.config import settings

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

logger = logging.getLogger(__name__)

REFINER_SYS_PROMPT = """You are a prompt engineer. Refine the given original prompt to match the user's specific requirement.
Guidelines:
1. Keep the original structure and proven best practices
2. Incorporate specific context from the user requirement
3. Ensure no original requirements are dropped unless overwritten
4. Return ONLY the refined prompt text, no markdown wrappers, no conversational text.
"""

class PromptRefiner:
    def __init__(self):
        self.use_llm = settings.llm_provider == "openai" and bool(settings.openai_api_key)
        self.client = OpenAI(api_key=settings.openai_api_key) if self.use_llm and OpenAI else None

    def refine(self, prompt: PromptEntry, requirement: StructuredRequirement) -> str:
        if self.use_llm and self.client:
            return self._llm_refine(prompt, requirement)
        return self._offline_refine(prompt, requirement)

    def _llm_refine(self, prompt: PromptEntry, requirement: StructuredRequirement) -> str:
        logger.info(f"Refining prompt '{prompt.title}' using LLM")
        try:
            user_msg = f"""
## Original Prompt
{prompt.prompt}

## Specific Requirement
Intent: {requirement.intent}
Tags: {', '.join(requirement.tags)}
Constraints: {', '.join(requirement.constraints)}
"""
            response = self.client.chat.completions.create(
                model=settings.llm_model,
                messages=[
                    {"role": "system", "content": REFINER_SYS_PROMPT},
                    {"role": "user", "content": user_msg}
                ],
                temperature=0.2
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"LLM refinement failed, falling back to offline: {e}")
            return self._offline_refine(prompt, requirement)

    def _offline_refine(self, prompt: PromptEntry, req: StructuredRequirement) -> str:
        refined = prompt.prompt
        refined += "\n\n--- Context from Requirement ---"
        refined += f"\nSpecific Goal: {req.intent}"
        if req.constraints:
            refined += "\nAdditional Constraints:\n" + "\n".join(f"- {c}" for c in req.constraints)
        if req.tags:
            refined += f"\nRelevant Technologies: {', '.join(req.tags)}"
        return refined
