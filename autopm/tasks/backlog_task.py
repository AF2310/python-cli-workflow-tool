from ..context import AutoPMContext
from rich.table import Table
from rich.panel import Panel

def list_backlog_handler(ctx: AutoPMContext):
    if not ctx.repo and not ctx.gl_project:
        ctx.console.print("[yellow]No platform connected.[/yellow]")
        return
        
    ctx.console.print(Panel("[bold cyan]Backlog (Open Issues)[/bold cyan]", expand=False))
    table = Table()
    table.add_column("ID", style="cyan")
    table.add_column("Title")
    table.add_column("Platform")
    
    if ctx.repo:
        try:
            issues = list(ctx.repo.get_issues(state="open"))
            for issue in issues[:10]:
                table.add_row(f"#{issue.number}", issue.title, "GitHub")
        except Exception as e:
            ctx.console.print(f"[yellow]GitHub error: {e}[/yellow]")
            
    if ctx.gl_project:
        try:
            issues = ctx.gl_project.issues.list(state="opened", per_page=10)
            for issue in issues:
                table.add_row(f"!{issue.iid}", issue.title, "GitLab")
        except Exception as e:
            ctx.console.print(f"[yellow]GitLab error: {e}[/yellow]")
            
    ctx.console.print(table)
