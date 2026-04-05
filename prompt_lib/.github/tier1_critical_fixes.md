# Tier 1: Critical Bug Fixes — Detailed Implementation

## Context

- **Project**: `c:\Users\sauyadav5\Personal-Projects\prompt-lib`
- **Python**: 3.10+, virtual env at `.venv\`
- **Framework**: FastAPI 0.135.2, Starlette 1.0.0, Jinja2 3.1.6
- **Problem**: ALL HTML routes (`/`, `/library`, `/feedback`) return HTTP 500

## Root Cause

Starlette 1.0.0 changed `TemplateResponse` API. The old positional-argument pattern causes `TypeError: unhashable type: 'dict'`. Must switch to keyword arguments.

---

## Step 1: Fix `app.py` — TemplateResponse calls + lifespan

**File**: `prompt_lib/app.py`

### 1A: Replace imports (line 2)

```python
# OLD (line 2):
from fastapi import FastAPI, Request, Form, BackgroundTasks

# NEW:
from fastapi import FastAPI, Request, Form, BackgroundTasks
from contextlib import asynccontextmanager
```

### 1B: Replace startup event with lifespan (lines 48-51)

```python
# OLD (lines 48-51):
@app.on_event("startup")
def startup_event():
    # Initialize DB schema
    init_db()

# DELETE those 4 lines entirely.
```

Add lifespan BEFORE the `app = FastAPI(...)` line (before line 25):

```python
@asynccontextmanager
async def lifespan(app):
    # Startup: Initialize DB schema
    init_db()
    yield
    # Shutdown: nothing needed
```

Update the FastAPI constructor (line 25):

```python
# OLD:
app = FastAPI(title="Prompt Library", description="Self-improving prompt library for AI agents")

# NEW:
app = FastAPI(
    title="Prompt Library",
    description="Self-improving prompt library for AI agents",
    lifespan=lifespan
)
```

### 1C: Fix GET `/` route (lines 57-62)

```python
# OLD:
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    conn, repo, _, _, _, _ = get_services()
    stats = repo.get_stats()
    conn.close()
    return templates.TemplateResponse("index.html", {"request": request, "stats": stats})

# NEW:
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    conn, repo, _, _, _, _ = get_services()
    stats = repo.get_stats()
    conn.close()
    return templates.TemplateResponse(
        name="index.html",
        request=request,
        context={"stats": stats}
    )
```

### 1D: Fix GET `/library` route (lines 64-80)

```python
# OLD:
@app.get("/library", response_class=HTMLResponse)
async def view_library(request: Request, domain: str = None, tag: str = None):
    conn, repo, _, _, _, _ = get_services()
    prompts = repo.get_all(domain=domain, tag=tag)
    stats = repo.get_stats()
    domains = list(set(p.domain for p in prompts))
    conn.close()
    return templates.TemplateResponse("library.html", {
        "request": request, 
        "prompts": prompts,
        "stats": stats,
        "domains": domains,
        "selected_domain": domain
    })

# NEW:
@app.get("/library", response_class=HTMLResponse)
async def view_library(request: Request, domain: str = None, tag: str = None):
    conn, repo, _, _, _, _ = get_services()
    prompts = repo.get_all(domain=domain, tag=tag)
    stats = repo.get_stats()
    domains = list(set(p.domain for p in prompts))
    conn.close()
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
```

### 1E: Fix GET `/feedback` route (lines 82-84)

The `/feedback` route does NOT pass `stats`, but `base.html` uses `{{ stats.total_prompts }}` in the sidebar. This will crash with `UndefinedError`. Fix by passing stats.

```python
# OLD:
@app.get("/feedback", response_class=HTMLResponse)
async def view_feedback(request: Request):
    return templates.TemplateResponse("feedback.html", {"request": request})

# NEW:
@app.get("/feedback", response_class=HTMLResponse)
async def view_feedback(request: Request):
    conn, repo, _, _, _, _ = get_services()
    stats = repo.get_stats()
    conn.close()
    return templates.TemplateResponse(
        name="feedback.html",
        request=request,
        context={"stats": stats}
    )
```

---

## Step 2: Add error handling to `/api/save` endpoint

**File**: `prompt_lib/app.py` (lines 156-175)

```python
# OLD:
@app.post("/api/save")
async def api_save(req: SaveFeedbackRequest):
    conn, repo, analyzer, _, _, feedback = get_services()
    try:
        structured = analyzer.analyze(req.requirement_text)
        new_prompt = feedback.create_prompt_from_success(
            structured, req.used_prompt, req.notes
        )
        emb = get_embedding(new_prompt.use_case)
        entry = repo.create(new_prompt, embedding=emb)
        return {"status": "success", "new_prompt_id": entry.id, "title": entry.title}
    finally:
        conn.close()

# NEW:
@app.post("/api/save")
async def api_save(req: SaveFeedbackRequest):
    conn, repo, analyzer, _, _, feedback = get_services()
    try:
        structured = analyzer.analyze(req.requirement_text)
        new_prompt = feedback.create_prompt_from_success(
            structured, req.used_prompt, req.notes
        )
        emb = get_embedding(new_prompt.use_case)
        entry = repo.create(new_prompt, embedding=emb)
        return {"status": "success", "new_prompt_id": entry.id, "title": entry.title}
    except Exception as e:
        logger.error(f"Failed to save feedback: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )
    finally:
        conn.close()
```

---

## Step 3: Verification

After making changes, run:

```bash
.venv\Scripts\python.exe -m prompt_lib.app
```

Then test these URLs in browser — all should return 200:
- `http://127.0.0.1:8000/` — Generate page
- `http://127.0.0.1:8000/library` — Library page
- `http://127.0.0.1:8000/feedback` — Feedback page

Test the feedback form:
1. Go to `/feedback`
2. Fill in "Original Requirement": `I needed a login page`
3. Fill in "Prompt Used": `Build a login page with email and password`
4. Click "Save to Library"
5. Should show success message with the saved prompt title
6. Go to `/library` — the new prompt should appear
