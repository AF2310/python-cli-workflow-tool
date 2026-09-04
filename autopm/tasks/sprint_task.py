from datetime import datetime, timedelta
from typing import Callable

from rich.panel import Panel
from rich.table import Table

from ..platform_ops import create_issue_both_platforms, create_platform_milestones
from ..tasks.security_task import fetch_code_scanning_alerts
from ..storage import get_current_sprint, get_velocity, load_data, save_data
from ..context import AutoPMContext

DEFAULT_SPRINT_GOAL = "Deliver high-value increments with automated quality & security gates"


def sanitize_goal(goal: str | None, default: str) -> str:
    return goal.strip() if goal and goal.strip() else default


def calculate_planning_points(ctx: AutoPMContext, target_points: int) -> dict:
    alerts = fetch_code_scanning_alerts(ctx, state="open")
    open_alerts = len(alerts)

    if open_alerts >= 10:
        security_points = 6
    elif open_alerts >= 1:
        security_points = 4
    else:
        security_points = 2

    quality_points = max(3, round(target_points * 0.2))
    feature_points = max(6, target_points - security_points - quality_points)

    total = feature_points + quality_points + security_points
    if total > target_points:
        feature_points = max(1, feature_points - (total - target_points))

    return {
        "feature": feature_points,
        "quality": quality_points,
        "security": security_points,
        "open_alerts": open_alerts,
    }


def create_planned_tasks(ctx: AutoPMContext, sprint: dict, planning_points: dict, dry_run: bool = False):
    items = [
        ("Feature delivery", planning_points["feature"]),
        ("Quality and tests", planning_points["quality"]),
        ("Security remediation", planning_points["security"]),
    ]
    for title, points in items:
        body = f"""**Sprint Goal**: {sprint['goal']}
**Story Points**: {points}

**Acceptance Criteria**:
- Code passes lint, tests, and security review
- Small, frequent commits
- PR description is clear"""
        create_issue_both_platforms(
            ctx,
            title=f"[{sprint['name']}] {title}",
            body=body,
            labels=["sprint", "ai-task"],
            dry_run=dry_run,
        )


def create_weekly_checkpoints(ctx: AutoPMContext, sprint: dict, start, end, dry_run: bool = False):
    total_days = (end - start).days
    if total_days < 7:
        return

    cursor = start + timedelta(days=7)
    index = 1
    while cursor < end:
        body = f"""**Sprint**: {sprint['name']}
**Checkpoint Date**: {cursor.isoformat()}

**Focus**:
- Mid-sprint progress review against sprint goal
- Blocker sweep and escalation actions
- Re-plan remaining capacity if needed"""
        create_issue_both_platforms(
            ctx,
            title=f"[{sprint['name']}] Weekly Checkpoint {index}: Mid-Sprint Review",
            body=body,
            labels=["sprint", "checkpoint", "ai-task"],
            dry_run=dry_run,
        )
        cursor += timedelta(days=7)
        index += 1


def _print_sprint_overview(ctx: AutoPMContext, sprint: dict, length: int, velocity: int, platforms: str) -> None:
    ctx.console.print(f"Sprint: [bold]{sprint['name']}[/bold]")
    ctx.console.print(f"Window: {sprint['start']} -> {sprint['end']} ({length} days)")
    ctx.console.print(f"Goal: {sprint['goal']}")
    ctx.console.print(f"Velocity: {velocity} points")
    ctx.console.print(f"Platforms: {platforms}")


def plan_sprint_handler(
    ctx: AutoPMContext,
    length: int,
    goal: str | None,
    auto_milestones: bool,
    auto_planning: bool,
    auto_checkpoints: bool,
    run_security_review: bool,
    dry_run: bool,
    security_review_callback: Callable[..., None],
):
    """Handle sprint planning workflow."""
    ctx.console.print(Panel("[bold green]AutoPM Sprint Planning[/bold green]", expand=False))
    if dry_run:
        ctx.console.print("[bold cyan][DRY RUN] DRY RUN MODE - no changes will be made[/bold cyan]\n")

    velocity = get_velocity(ctx)
    start = datetime.now().date()
    end = start + timedelta(days=length)

    data = load_data(ctx)
    sprint = {
        "name": f"Sprint {len(data.get('sprints', [])) + 1}",
        "start": str(start),
        "end": str(end),
        "goal": sanitize_goal(goal, DEFAULT_SPRINT_GOAL),
        "total_points": velocity,
        "status": "in-progress",
    }

    if not dry_run:
        data.setdefault("sprints", []).append(sprint)
        save_data(ctx, data)

    _, platforms = ctx.platform_status()
    _print_sprint_overview(ctx, sprint=sprint, length=length, velocity=velocity, platforms=platforms)

    if auto_milestones:
        create_platform_milestones(ctx, sprint=sprint, start=start, end=end, dry_run=dry_run)

    if auto_planning:
        planning_points = calculate_planning_points(ctx, sprint["total_points"])
        table = Table(title="Sprint Point Allocation")
        table.add_column("Track")
        table.add_column("Points", justify="right")
        table.add_row("Feature delivery", str(planning_points["feature"]))
        table.add_row("Quality / tests", str(planning_points["quality"]))
        table.add_row("Security / remediation", str(planning_points["security"]))
        table.add_row("[bold]Total[/bold]", str(planning_points["feature"] + planning_points["quality"] + planning_points["security"]))
        ctx.console.print(table)
        create_planned_tasks(ctx, sprint=sprint, planning_points=planning_points, dry_run=dry_run)

    if auto_checkpoints:
        create_weekly_checkpoints(ctx, sprint=sprint, start=start, end=end, dry_run=dry_run)

    if run_security_review:
        ctx.console.print("\n[bold]Triggering security review...[/bold]")
        security_review_callback(dry_run=dry_run)


def auto_sprint_handler(
    ctx: AutoPMContext,
    length: int,
    goal: str | None,
    force_new: bool,
    run_security_review: bool,
    dry_run: bool,
    plan_sprint_callback: Callable[..., None],
):
    """Handle automatic sprint creation and hand off to sprint planning."""
    ctx.console.print(Panel("[bold green]AutoPM Automatic Sprint Creation[/bold green]", expand=False))

    data = load_data(ctx)
    current = get_current_sprint(data)
    today = datetime.now().date()

    if current and not force_new:
        current_end = datetime.fromisoformat(current["end"]).date()
        if current_end >= today:
            ctx.console.print(
                f"[yellow]Active sprint: {current['name']} ({current['start']} -> {current['end']}). Use --force-new to create another.[/yellow]"
            )
            return

    if current and not dry_run:
        current["status"] = "completed"
        save_data(ctx, data)

    suggested_goal = goal
    if not suggested_goal:
        completed = [s for s in data.get("sprints", []) if s.get("status") == "completed"]
        if completed:
            suggested_goal = f"Build on {completed[-1]['name']} outcomes and deliver top-priority backlog value"
        else:
            suggested_goal = "Deliver high-value increments with automated quality and security gates"

    plan_sprint_callback(
        length=length,
        goal=suggested_goal,
        auto_milestones=True,
        auto_planning=True,
        auto_checkpoints=True,
        run_security_review=run_security_review,
        dry_run=dry_run,
    )
