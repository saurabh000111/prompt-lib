import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown
from typing import Optional
import asyncio
import os

from prompt_lib.config import get_feedback_mode, set_feedback_mode
from prompt_lib.db.database import init_db, get_db
from prompt_lib.db.repository import PromptRepository
from prompt_lib.db.seed import SEED_PROMPTS
from prompt_lib.embeddings.engine import get_embedding
from prompt_lib.agents.analyzer import RequirementAnalyzer
from prompt_lib.agents.searcher import PromptSearcher
from prompt_lib.agents.refiner import PromptRefiner
from prompt_lib.agents.feedback import FeedbackAgent
from prompt_lib.output.writer import OutputWriter

app = typer.Typer(help="Prompt Library CLI - AI Agent Middleware")
console = Console()

def get_services():
    init_db()
    db = get_db()
    repo = PromptRepository(db)
    analyzer = RequirementAnalyzer()
    searcher = PromptSearcher(repo)
    refiner = PromptRefiner()
    feedback = FeedbackAgent()
    return db, repo, analyzer, searcher, refiner, feedback

@app.command()
def seed():
    """Seed the database with 15 starter prompts."""
    db, repo, _, _, _, _ = get_services()
    try:
        with console.status("[bold green]Seeding prompt library (this may take a moment to compute embeddings)..."):
            added = 0
            for p in SEED_PROMPTS:
                emb = get_embedding(p.intent if hasattr(p, 'intent') else p.use_case)
                repo.create(p, embedding=emb)
                added += 1
        console.print(f"✅ [bold green]Seeded {added} prompts into the library.[/bold green]")
    finally:
        db.close()

@app.command()
def list(domain: Optional[str] = typer.Option(None, "--domain", "-d"), tag: Optional[str] = typer.Option(None, "--tag", "-t")):
    """List all prompts in the library."""
    db, repo, _, _, _, _ = get_services()
    try:
        prompts = repo.get_all(domain=domain, tag=tag)
        table = Table(title="Prompt Library")
        table.add_column("Title", style="cyan")
        table.add_column("Domain", style="magenta")
        table.add_column("Complexity", style="yellow")
        table.add_column("Tags", style="green")
        table.add_column("Score", style="blue")

        for p in prompts:
            tags_str = ", ".join(p.tags[:3]) + ("..." if len(p.tags) > 3 else "")
            score = f"{int(p.success_rate * 100)}%"
            table.add_row(p.title, p.domain, p.complexity, tags_str, score)

        console.print(table)
        console.print(f"Total: {len(prompts)} prompts")
    finally:
        db.close()

@app.command()
def search(query: str, limit: int = typer.Option(5, "--limit", "-l")):
    """Semantic search for prompts."""
    db, repo, analyzer, searcher, _, _ = get_services()
    try:
        with console.status("[bold blue]Searching library..."):
            structured = analyzer.analyze(query)
            results = searcher.search(structured, limit=limit)
        
        if not results:
            console.print("❌ No matching prompts found.")
            return

        for idx, result in enumerate(results, 1):
            console.print(f"{idx}. [bold cyan]{result.prompt.title}[/bold cyan] ([green]{int(result.score * 100)}% match[/green])")
            console.print(f"   Domain: {result.prompt.domain} | Tags: {', '.join(result.matched_tags)}")
            console.print(f"   Use case: {result.prompt.use_case[:100]}...\n")
    finally:
        db.close()

@app.command()
def generate(requirement: str):
    """Generate a refined prompt from a requirement description."""
    db, repo, analyzer, searcher, refiner, _ = get_services()
    try:
        with console.status("[bold blue]Analyzing requirement & searching library..."):
            structured = analyzer.analyze(requirement)
            results = searcher.search(structured, limit=1)
            
        if not results:
            console.print("❌ No matching prompts found. Try a different requirement.")
            return
            
        best = results[0]
        console.print(f"Match: [bold cyan]{best.prompt.title}[/bold cyan] ({int(best.score * 100)}%)")
        
        with console.status("[bold blue]Refining prompt..."):
            final_prompt = refiner.refine(best.prompt, structured)
            path = asyncio.run(OutputWriter.write_prompt_file(final_prompt, best.prompt, structured))
            repo.log_usage(best.prompt.id, requirement)
            
        console.print(f"✅ [bold green]Prompt written to {path}[/bold green]")
    finally:
        db.close()

@app.command()
def stats():
    """Show library analytics."""
    db, repo, _, _, _, _ = get_services()
    try:
        s = repo.get_stats()
        panel = Panel(f"""Total Prompts: [cyan]{s['total_prompts']}[/cyan]
Total Usages: [yellow]{s['total_usages']}[/yellow]
Avg Success Rate: [green]{int(s['avg_success_rate'] * 100)}%[/green]""", title="Library Stats", expand=False)
        console.print(panel)
    finally:
        db.close()

@app.command()
def mode(set: Optional[str] = typer.Option(None, "--set", "-s", help="Set the mode: mcp, direct, auto")):
    """Check or update the current feedback mode."""
    if set:
        try:
            new_mode = set_feedback_mode(set)
            console.print(f"✅ Feedback mode set to [bold cyan]{new_mode}[/bold cyan]")
        except ValueError as e:
            console.print(f"❌ [bold red]{e}[/bold red]")
    else:
        current = get_feedback_mode()
        console.print(f"Current feedback mode: [bold cyan]{current}[/bold cyan]")
        if current == "direct":
            console.print("[yellow]MCP write tools are currently disabled. Using REST API for feedback.[/yellow]")
        elif current == "mcp":
            console.print("[green]Feedback is routed through the MCP server.[/green]")
        else:
            console.print("[green]Automatic mode: MCP preferred, REST fallback enabled.[/green]")

@app.command()
def save():
    """Save a successful prompt back to the library interactively."""
    db, repo, analyzer, _, _, feedback = get_services()
    try:
        req = typer.prompt("Original Requirement")
        prompt_used = typer.prompt("Prompt Used")
        notes = typer.prompt("Implementation Notes", default="")
        
        with console.status("[bold blue]Processing feedback..."):
            structured = analyzer.analyze(req)
            new_prompt = feedback.create_prompt_from_success(structured, prompt_used, notes)
            emb = get_embedding(new_prompt.use_case)
            entry = repo.create(new_prompt, embedding=emb)
            
        console.print(f"✅ [bold green]Saved '{entry.title}' to library![/bold green]")
    finally:
        db.close()

if __name__ == "__main__":
    app()
