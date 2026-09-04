from rich.panel import Panel
from rich.table import Table

from ..context import AutoPMContext
from ..tasks.security_task import fetch_code_scanning_alerts, summarize_alert_severity
from ..tasks.sprint_task import calculate_planning_points
from ..storage import get_current_sprint, get_velocity, load_data, save_data, sprint_commit_count


def daily_standup_handler(ctx: AutoPMContext):
    """Show sprint context plus recent commit activity for daily sync."""
    ctx.console.print(Panel("[bold blue]AutoPM Daily Standup[/bold blue]", expand=False))
    data = load_data(ctx)
    sprint = get_current_sprint(data)
    if sprint:
        ctx.console.print(f"Active Sprint: [green]{sprint['name']}[/green] — {sprint['goal']}")
    else:
        ctx.console.print("[yellow]No active sprint.[/yellow]")

    if ctx.local_repo:
        try:
            for commit in list(ctx.local_repo.iter_commits(max_count=8)):
                ctx.console.print(f"  • {commit.message.splitlines()[0]}")
        except Exception:
            ctx.console.print("[yellow]No commits yet.[/yellow]")


def personal_sm_handler(ctx: AutoPMContext, top_n_commits: int, include_security: bool):
    """Run personal scrum prompts, recent activity, and optional security snapshot."""
    ctx.console.print(Panel("[bold blue]AutoPM Personal Scrum Master[/bold blue]", expand=False))
    data = load_data(ctx)
    sprint = get_current_sprint(data)
    if sprint:
        ctx.console.print(f"Current Sprint: [green]{sprint['name']}[/green]")
        ctx.console.print(f"Goal: {sprint['goal']}")
    else:
        ctx.console.print("[yellow]No active sprint.[/yellow]")

    prompts = Table(title="Daily Personal Scrum")
    prompts.add_column("Prompt")
    prompts.add_column("Guidance")
    prompts.add_row("Yesterday", "List completed commits and merged PRs")
    prompts.add_row("Today", "Pick 1-3 high-impact tasks")
    prompts.add_row("Blockers", "Capture dependency/review delays")
    ctx.console.print(prompts)

    if ctx.local_repo:
        try:
            for commit in list(ctx.local_repo.iter_commits(max_count=top_n_commits)):
                ctx.console.print(f"  • {commit.hexsha[:7]}  {commit.message.splitlines()[0]}")
        except Exception:
            pass

    if include_security and ctx.repo:
        alerts = fetch_code_scanning_alerts(ctx, state="open")
        counts = summarize_alert_severity(alerts)
        if counts:
            table = Table(title="Open Security Alerts")
            table.add_column("Severity")
            table.add_column("Count", justify="right")
            for level in ["critical", "high", "medium", "low", "warning", "note", "error", "unknown"]:
                if level in counts:
                    table.add_row(level.capitalize(), str(counts[level]))
            ctx.console.print(table)


def sprint_summary_handler(ctx: AutoPMContext, include_planning: bool):
    """Print sprint summary and optional next-sprint allocation suggestion."""
    ctx.console.print(Panel("[bold magenta]AutoPM Sprint Summary[/bold magenta]", expand=False))
    data = load_data(ctx)
    sprints = data.get("sprints", [])
    if not sprints:
        ctx.console.print("[red]No sprints found.[/red]")
        return

    latest = sprints[-1]
    commits = sprint_commit_count(ctx, latest)
    target = latest.get("total_points", get_velocity(ctx))

    summary = Table(title=f"Summary: {latest['name']}")
    summary.add_column("Metric")
    summary.add_column("Value")
    summary.add_row("Status", latest.get("status", "unknown"))
    summary.add_row("Sprint goal", latest.get("goal", "n/a"))
    summary.add_row("Dates", f"{latest.get('start', '?')} -> {latest.get('end', '?')}")
    summary.add_row("Target points", str(target))
    summary.add_row("Commits in sprint", str(commits))
    ctx.console.print(summary)

    if include_planning:
        planning_points = calculate_planning_points(ctx, target)
        plan = Table(title="Next Sprint Planning Suggestion")
        plan.add_column("Track")
        plan.add_column("Suggested Points", justify="right")
        plan.add_row("Feature delivery", str(planning_points["feature"]))
        plan.add_row("Quality / tests", str(planning_points["quality"]))
        plan.add_row("Security / remediation", str(planning_points["security"]))
        ctx.console.print(plan)


def retrospective_handler(ctx: AutoPMContext):
    """Close active sprint and append commit count to velocity history."""
    ctx.console.print(Panel("[bold magenta]AutoPM Retrospective[/bold magenta]", expand=False))
    data = load_data(ctx)
    if not data.get("sprints"):
        ctx.console.print("[red]No sprints recorded yet.[/red]")
        return

    last = data["sprints"][-1]
    if last.get("status") == "completed":
        ctx.console.print(f"[yellow]Sprint {last['name']} already completed.[/yellow]")
        return

    commits = sprint_commit_count(ctx, last)
    last["status"] = "completed"
    data.setdefault("velocity_history", []).append(commits)
    save_data(ctx, data)

    ctx.console.print(f"Sprint [bold]{last['name']}[/bold] completed.")
    ctx.console.print(f"Commits this sprint: [cyan]{commits}[/cyan]")


def measure_handler(ctx: AutoPMContext):
    """Display basic commit count metric."""
    ctx.console.print(Panel("[bold cyan]AutoPM Productivity[/bold cyan]", expand=False))
    if ctx.local_repo:
        ctx.console.print(f"Total commits: [cyan]{len(list(ctx.local_repo.iter_commits()))}[/cyan]")
    else:
        ctx.console.print("[yellow]No local git repo.[/yellow]")


def groom_handler(ctx: AutoPMContext):
    """Show backlog hygiene reminder."""
    ctx.console.print(Panel("[bold yellow]AutoPM Backlog Grooming[/bold yellow]", expand=False))
    ctx.console.print("Tip: Add clear acceptance criteria and labels to open issues.")
