from rich.table import Table
from rich.panel import Panel
from ..context import AutoPMContext

def templates_info_handler(ctx: AutoPMContext):
    ctx.console.print(Panel("[bold green]Template Variables[/bold green]", expand=False))
    
    table = Table("Variable", "Description")
    table.add_row("$generated_at", "Timestamp of generation")
    table.add_row("$repo_path", "Absolute path to repository")
    table.add_row("$branch", "Current git branch")
    table.add_row("$active_sprint", "Name of the active sprint")
    table.add_row("$task_type", "Inferred task type (e.g., security, sprint)")
    table.add_row("$changed_files", "List of modified files")
    table.add_row("$title", "Task title")
    table.add_row("$labels", "Task labels")
    table.add_row("$body", "Task instructions/body")
    table.add_row("$deliverables", "Checklist of expected deliverables")
    
    ctx.console.print(table)
    ctx.console.print("\n[dim]To override defaults, create .autopm/templates/ai_task_prompt.md[/dim]")
