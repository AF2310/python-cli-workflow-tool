from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from ..context import AutoPMContext
from ..storage import load_data, get_current_sprint
from .security_task import fetch_code_scanning_alerts

def dashboard_handler(ctx: AutoPMContext):
    layout = Layout()
    layout.split_column(
        Layout(name="upper", ratio=1),
        Layout(name="lower", ratio=1)
    )
    layout["upper"].split_row(
        Layout(name="sprint", ratio=2),
        Layout(name="alerts", ratio=1)
    )
    
    data = load_data(ctx)
    sprint = get_current_sprint(data)
    
    if sprint:
        sprint_content = f"Active Sprint: {sprint['name']}\nGoal: {sprint['goal']}\nStart: {sprint['start']}\nEnd: {sprint['end']}"
    else:
        sprint_content = "No active sprint."
        
    layout["sprint"].update(Panel(sprint_content, title="[bold blue]Sprint Context[/bold blue]"))
    
    alerts = fetch_code_scanning_alerts(ctx)
    alerts_content = f"Total Open Alerts: {len(alerts)}"
    layout["alerts"].update(Panel(alerts_content, title="[bold red]Security Alerts[/bold red]"))
    
    commit_table = Table(show_header=False, box=None)
    commit_table.add_column("Hash", style="dim")
    commit_table.add_column("Message")
    if ctx.local_repo:
        try:
            for commit in list(ctx.local_repo.iter_commits(max_count=5)):
                commit_table.add_row(commit.hexsha[:7], commit.message.splitlines()[0])
        except Exception:
            commit_table.add_row("", "No commits yet")
    else:
        commit_table.add_row("", "No local git repo")
    layout["lower"].update(Panel(commit_table, title="[bold cyan]Recent Activity[/bold cyan]"))
    
    ctx.console.print(layout)
