import logging
from fastapi import FastAPI, Request, Form, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import os

from prompt_lib.config import settings
from prompt_lib.db.schema import init_db, get_db_connection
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

# Initialize FastAPI app
app = FastAPI(title="Prompt Library", description="Self-improving prompt library for AI agents")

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
    conn = get_db_connection()
    repo = PromptRepository(conn)
    analyzer = RequirementAnalyzer()
    searcher = PromptSearcher(repo)
    refiner = PromptRefiner()
    feedback = FeedbackAgent()
    return conn, repo, analyzer, searcher, refiner, feedback

@app.on_event("startup")
def startup_event():
    # Initialize DB schema
    init_db()

# -----------------------------------------------------------------
# 🌐 WEB UI ROUTES
# -----------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    conn, repo, _, _, _, _ = get_services()
    stats = repo.get_stats()
    return templates.TemplateResponse(request=request, name="index.html", context={"stats": stats})

@app.get("/library", response_class=HTMLResponse)
async def view_library(request: Request, domain: str = None, tag: str = None):
    conn, repo, _, _, _, _ = get_services()
    prompts = repo.get_all(domain=domain, tag=tag)
    stats = repo.get_stats()
    
    # Get unique domains and tags for simple filtering UI
    domains = list(set(p.domain for p in prompts))
    
    conn.close()
    return templates.TemplateResponse(request=request, name="library.html", context={
        "prompts": prompts,
        "stats": stats,
        "domains": domains,
        "selected_domain": domain
    })

@app.get("/feedback", response_class=HTMLResponse)
async def view_feedback(request: Request):
    return templates.TemplateResponse(request=request, name="feedback.html", context={})

# -----------------------------------------------------------------
# 🧱 REST API ROUTES 
# -----------------------------------------------------------------

class GenerateRequest(BaseModel):
    requirement: str
    refine: bool = True

@app.post("/api/generate")
async def api_generate(req: GenerateRequest, background_tasks: BackgroundTasks):
    conn, repo, analyzer, searcher, refiner, _ = get_services()
    try:
        # 1. Analyze
        structured = analyzer.analyze(req.requirement)
        
        # 2. Search
        results = searcher.search(structured, limit=1)
        if not results:
            conn.close()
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
        conn.close()

class SeedRequest(BaseModel):
    pass

@app.post("/api/seed")
async def api_seed():
    conn, repo, _, _, _, _ = get_services()
    try:
        added = 0
        for p in SEED_PROMPTS:
            # Generate embedding for seed prompts
            emb = get_embedding(p.intent if hasattr(p, 'intent') else p.use_case)
            repo.create(p, embedding=emb)
            added += 1
        return {"status": "success", "seeded_count": added}
    finally:
        conn.close()
        
class SaveFeedbackRequest(BaseModel):
    requirement_text: str
    used_prompt: str
    notes: str = ""

@app.post("/api/save")
async def api_save(req: SaveFeedbackRequest):
    conn, repo, analyzer, _, _, feedback = get_services()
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
    finally:
        conn.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("prompt_lib.app:app", host=settings.app_host, port=settings.app_port, reload=True)
