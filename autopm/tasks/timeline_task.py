from rich.panel import Panel
from rich.table import Table

from ..tasks.security_task import write_full_ci_cd
from ..storage import load_data
from ..context import AutoPMContext


def setup_workflow_handler(ctx: AutoPMContext):
    write_full_ci_cd(ctx)


def project_timeline_handler(ctx: AutoPMContext):
    ctx.console.print(Panel("[bold cyan]AutoPM Project Timeline[/bold cyan]", expand=False))

    _, platforms = ctx.platform_status()
    ctx.console.print(f"Platforms: {platforms}\n")

    data = load_data(ctx)
    sprints = data.get("sprints", [])
    if sprints:
        timeline = Table(title="Sprints Timeline")
        timeline.add_column("Sprint")
        timeline.add_column("Dates")
        timeline.add_column("Goal")
        timeline.add_column("Status")
        for s in sprints[-5:]:
            goal = s.get("goal", "")
            goal_text = goal[:40] + "..." if len(goal) > 40 else goal
            timeline.add_row(s.get("name", "?"), f"{s.get('start', '?')} -> {s.get('end', '?')}", goal_text, s.get("status", "?"))
        ctx.console.print(timeline)
    else:
        ctx.console.print("[yellow]No sprints recorded yet.[/yellow]")

    if ctx.repo:
        try:
            open_count = ctx.repo.get_issues(state="open").totalCount
            closed_count = ctx.repo.get_issues(state="closed").totalCount
            gh = Table(title="GitHub Project Status")
            gh.add_column("Metric")
            gh.add_column("Count", justify="right")
            gh.add_row("Open issues", str(open_count))
            gh.add_row("Closed issues", str(min(closed_count, 100)))
            ctx.console.print(gh)
        except Exception as error:
            ctx.console.print(f"[yellow]GitHub data: {error}[/yellow]")

    if ctx.gl_project:
        try:
            milestones = ctx.gl_project.milestones.list(state="active", get_all=True)
            issues = ctx.gl_project.issues.list(state="opened", get_all=True)
            gl = Table(title="GitLab Project Status")
            gl.add_column("Metric")
            gl.add_column("Count", justify="right")
            gl.add_row("Active milestones", str(len(milestones)))
            gl.add_row("Open issues", str(len(issues)))
            ctx.console.print(gl)
        except Exception as error:
            ctx.console.print(f"[yellow]GitLab data: {error}[/yellow]")
