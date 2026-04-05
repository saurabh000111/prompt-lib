import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Form, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import os

from prompt_lib.config import settings, get_feedback_mode, set_feedback_mode
from prompt_lib.db.database import init_db, get_db
from prompt_lib.db.repository import PromptRepository
from prompt_lib.db.seed import SEED_PROMPTS
from prompt_lib.embeddings.engine import get_embedding
from prompt_lib.agents.analyzer import RequirementAnalyzer
from prompt_lib.agents.searcher import PromptSearcher
from prompt_lib.agents.refiner import PromptRefiner
from prompt_lib.agents.feedback import FeedbackAgent
from prompt_lib.output.writer import OutputWriter

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    # Startup: Initialize DB schema
    init_db()
    yield
    # Shutdown: nothing needed


# Initialize FastAPI app
app = FastAPI(
    title="Prompt Library",
    description="Self-improving prompt library for AI agents",
    lifespan=lifespan
)

# Ensure static and templates dirs exist
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
static_dir = os.path.join(BASE_DIR, "static")
templates_dir = os.path.join(BASE_DIR, "templates")

if not os.path.exists(static_dir): os.makedirs(static_dir)
if not os.path.exists(templates_dir): os.makedirs(templates_dir)

app.mount("/static", StaticFiles(directory=static_dir), name="static")
templates = Jinja2Templates(directory=templates_dir)


# Initialize Services dependency injection (simplified for this app)
def get_services():
    db = get_db()
    repo = PromptRepository(db)
    analyzer = RequirementAnalyzer()
    searcher = PromptSearcher(repo)
    refiner = PromptRefiner()
    feedback = FeedbackAgent()
    return db, repo, analyzer, searcher, refiner, feedback


# -----------------------------------------------------------------
# 🌐 WEB UI ROUTES
# -----------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    db, repo, _, _, _, _ = get_services()
    stats = repo.get_stats()
    db.close()
    return templates.TemplateResponse(
        name="index.html",
        request=request,
        context={"stats": stats}
    )

@app.get("/library", response_class=HTMLResponse)
async def view_library(request: Request, domain: str = None, tag: str = None):
    db, repo, _, _, _, _ = get_services()
    prompts = repo.get_all(domain=domain, tag=tag)
    stats = repo.get_stats()

    # Get unique domains for simple filtering UI
    domains = list(set(p.domain for p in prompts))

    db.close()
    return templates.TemplateResponse(
        name="library.html",
        request=request,
        context={
            "prompts": prompts,
            "stats": stats,
            "domains": domains,
            "selected_domain": domain
        }
    )

@app.get("/feedback", response_class=HTMLResponse)
async def view_feedback(request: Request):
    db, repo, _, _, _, _ = get_services()
    stats = repo.get_stats()
    db.close()
    return templates.TemplateResponse(
        name="feedback.html",
        request=request,
        context={"stats": stats}
    )


# -----------------------------------------------------------------
# 🧱 REST API ROUTES
# -----------------------------------------------------------------

class GenerateRequest(BaseModel):
    requirement: str
    refine: bool = True

@app.post("/api/generate")
async def api_generate(req: GenerateRequest, background_tasks: BackgroundTasks):
    db, repo, analyzer, searcher, refiner, _ = get_services()
    try:
        # 1. Analyze
        structured = analyzer.analyze(req.requirement)

        # 2. Search
        results = searcher.search(structured, limit=1)
        if not results:
            return JSONResponse({"status": "error", "message": "No matching prompts found"})

        best = results[0]

        # 3. Refine
        if req.refine:
            final_prompt = refiner.refine(best.prompt, structured)
        else:
            final_prompt = best.prompt.prompt

        # 4. Generate Output
        content = OutputWriter.render_prompt_content(final_prompt, best.prompt, structured)

        # Write to disk in background
        background_tasks.add_task(OutputWriter.write_prompt_file, final_prompt, best.prompt, structured)

        # Log usage
        repo.log_usage(best.prompt.id, req.requirement)

        return {
            "status": "success",
            "match": best.prompt.title,
            "score": round(best.score * 100),
            "content": content,
            "structured": structured.model_dump()
        }
    finally:
        db.close()

class SeedRequest(BaseModel):
    pass

@app.post("/api/seed")
async def api_seed():
    db, repo, _, _, _, _ = get_services()
    try:
        added = 0
        for p in SEED_PROMPTS:
            # Generate embedding for seed prompts
            emb = get_embedding(p.intent if hasattr(p, 'intent') else p.use_case)
            repo.create(p, embedding=emb)
            added += 1
        return {"status": "success", "seeded_count": added}
    finally:
        db.close()

class SaveFeedbackRequest(BaseModel):
    requirement_text: str
    used_prompt: str
    notes: str = ""

@app.post("/api/save")
async def api_save(req: SaveFeedbackRequest):
    db, repo, analyzer, _, _, feedback = get_services()
    try:
        # Analyze original requirement
        structured = analyzer.analyze(req.requirement_text)

        # Generate reusable prompt from success
        new_prompt = feedback.create_prompt_from_success(
            structured, req.used_prompt, req.notes
        )

        # Generate embedding
        emb = get_embedding(new_prompt.use_case)

        # Save to DB
        entry = repo.create(new_prompt, embedding=emb)
        return {"status": "success", "new_prompt_id": entry.id, "title": entry.title}
    except Exception as e:
        logger.error(f"Failed to save feedback: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )
    finally:
        db.close()


# --- REST API for programmatic access ---

@app.get("/api/prompts")
async def api_list_prompts(domain: str = None, tag: str = None):
    """List all prompts, optionally filtered by domain or tag."""
    db, repo, _, _, _, _ = get_services()
    try:
        prompts = repo.get_all(domain=domain, tag=tag)
        return {
            "status": "success",
            "count": len(prompts),
            "prompts": [p.model_dump(exclude={"embedding"}) for p in prompts]
        }
    finally:
        db.close()


@app.get("/api/prompts/{prompt_id}")
async def api_get_prompt(prompt_id: str):
    """Get a specific prompt by ID."""
    db, repo, _, _, _, _ = get_services()
    try:
        entry = repo.get_by_id(prompt_id)
        if not entry:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Prompt not found"}
            )
        return {
            "status": "success",
            "prompt": entry.model_dump(exclude={"embedding"})
        }
    finally:
        db.close()


@app.delete("/api/prompts/{prompt_id}")
async def api_delete_prompt(prompt_id: str):
    """Delete a prompt by ID."""
    db, repo, _, _, _, _ = get_services()
    try:
        deleted = repo.delete(prompt_id)
        if not deleted:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Prompt not found"}
            )
        return {"status": "success", "message": "Prompt deleted"}
    finally:
        db.close()


@app.get("/api/stats")
async def api_stats():
    """Get library statistics."""
    db, repo, _, _, _, _ = get_services()
    try:
        stats = repo.get_stats()
        return {"status": "success", "stats": stats}
    finally:
        db.close()


# --- Feedback mode management ---

class ModeRequest(BaseModel):
    mode: str  # "mcp", "direct", or "auto"

@app.get("/api/mode")
async def api_get_mode():
    """
    Get the current feedback mode.
    Agents should call this first to decide whether to use MCP or REST API.
    """
    mode = get_feedback_mode()
    return {
        "status": "success",
        "mode": mode,
        "mcp_writes_enabled": mode in ("mcp", "auto"),
        "description": {
            "mcp": "All feedback flows through MCP server",
            "direct": "MCP write tools are disabled — use REST API directly",
            "auto": "MCP tools available, REST API also works as fallback",
        }.get(mode, "unknown")
    }

@app.put("/api/mode")
async def api_set_mode(req: ModeRequest):
    """
    Toggle the feedback mode at runtime (no restart needed).
    Valid values: 'mcp', 'direct', 'auto'
    """
    try:
        new_mode = set_feedback_mode(req.mode)
        return {
            "status": "success",
            "mode": new_mode,
            "mcp_writes_enabled": new_mode in ("mcp", "auto"),
            "message": f"Feedback mode set to '{new_mode}'"
        }
    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": str(e)}
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("prompt_lib.app:app", host=settings.app_host, port=settings.app_port, reload=True)
