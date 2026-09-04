import typer

from .context import get_context
from .tasks.automation_task import (
    install_automation_handler,
    on_commit_handler,
    repo_bootstrap_handler,
    session_start_handler,
    status_automation_handler,
    uninstall_automation_handler,
)
from .tasks.security_task import codeql_status_handler, security_review_handler
from .tasks.sprint_task import auto_sprint_handler, plan_sprint_handler
from .tasks.standup_task import (
    daily_standup_handler,
    groom_handler,
    measure_handler,
    personal_sm_handler,
    retrospective_handler,
    sprint_summary_handler,
)
from .tasks.timeline_task import project_timeline_handler, setup_workflow_handler
from .tasks.init_task import init_handler
from .tasks.dashboard_task import dashboard_handler
from .tasks.backlog_task import list_backlog_handler
from .tasks.templates_info_task import templates_info_handler
from .tasks.timeline_task import project_timeline_handler, setup_workflow_handler

app = typer.Typer(help="AutoPM — Full Scrum + Workflow + Security (You + AI Coding Agent)")

@app.command()
def init():
    """Interactive setup wizard for setting up tokens and defaults."""
    init_handler(get_context())

@app.command()
def dashboard():
    """Display an advanced terminal dashboard for active sprint and security."""
    dashboard_handler(get_context())

@app.command()
def backlog():
    """List open issues from the connected platform (GitHub/GitLab)."""
    list_backlog_handler(get_context())

@app.command("hooks-status")
def hooks_status():
    """Check the installation status of AutoPM git hooks."""
    status_automation_handler(get_context())

@app.command("hooks-uninstall")
def hooks_uninstall():
    """Uninstall AutoPM git hooks from the local repository."""
    uninstall_automation_handler(get_context())

@app.command("templates-info")
def templates_info():
    """Display documentation on available AI template variables."""
    templates_info_handler(get_context())


@app.command()
def plan_sprint(
    length: int = typer.Option(14, help="Sprint length in days"),
    goal: str | None = typer.Option(None, help="Sprint goal"),
    auto_milestones: bool = typer.Option(True, "--auto-milestones/--no-auto-milestones"),
    auto_planning: bool = typer.Option(True, "--auto-planning/--no-auto-planning"),
    auto_checkpoints: bool = typer.Option(True, "--auto-checkpoints/--no-auto-checkpoints"),
    run_security_review: bool = typer.Option(True, "--run-security-review/--skip-security-review"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview what would be created without side effects"),
):
    """Plan a sprint and optionally create milestones, tasks, checkpoints, and security review."""
    plan_sprint_handler(
        get_context(),
        length=length,
        goal=goal,
        auto_milestones=auto_milestones,
        auto_planning=auto_planning,
        auto_checkpoints=auto_checkpoints,
        run_security_review=run_security_review,
        dry_run=dry_run,
        security_review_callback=security_review,
    )


@app.command()
def security_review(
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without creating issues"),
):
    """Create security review tasks and refresh CI/CD security workflow."""
    security_review_handler(get_context(), dry_run=dry_run)


@app.command("auto-sprint")
def auto_sprint(
    length: int = typer.Option(14, help="Sprint length in days"),
    goal: str | None = typer.Option(None, help="Optional sprint goal override"),
    force_new: bool = typer.Option(False, "--force-new/--no-force-new"),
    run_security_review: bool = typer.Option(True, "--run-security-review/--skip-security-review"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without side effects"),
):
    """Create next sprint automatically using AutoPM defaults."""
    auto_sprint_handler(
        get_context(),
        length=length,
        goal=goal,
        force_new=force_new,
        run_security_review=run_security_review,
        dry_run=dry_run,
        plan_sprint_callback=plan_sprint,
    )


@app.command("codeql-status")
def codeql_status(
    state: str = typer.Option("open", help="Alert state: open, closed, dismissed, fixed, all"),
    ref: str | None = typer.Option(None, help="Branch ref, e.g. refs/heads/main"),
):
    """Show CodeQL alert summary for the connected GitHub repository."""
    codeql_status_handler(get_context(), state=state, ref=ref)


@app.command()
def daily_standup():
    """Show quick standup view with active sprint and recent commits."""
    daily_standup_handler(get_context())


@app.command("personal-sm")
def personal_sm(
    top_n_commits: int = typer.Option(5, help="Recent commits to show"),
    include_security: bool = typer.Option(True, "--include-security/--no-security"),
):
    """Run personal scrum-master check-in for solo workflow."""
    personal_sm_handler(get_context(), top_n_commits=top_n_commits, include_security=include_security)


@app.command("sprint-summary")
def sprint_summary(
    include_planning: bool = typer.Option(True, "--include-planning/--no-planning"),
):
    """Summarize current sprint and show planning recommendation."""
    sprint_summary_handler(get_context(), include_planning=include_planning)


@app.command()
def retrospective():
    """Close active sprint and record velocity."""
    retrospective_handler(get_context())


@app.command()
def measure():
    """Display basic local productivity metrics."""
    measure_handler(get_context())


@app.command()
def groom():
    """Show backlog grooming reminder."""
    groom_handler(get_context())


@app.command()
def setup_workflow():
    """Write CI/CD workflow file for security + build pipeline."""
    setup_workflow_handler(get_context())


@app.command("project-timeline")
def project_timeline():
    """Display sprint timeline and connected platform status."""
    project_timeline_handler(get_context())


@app.command("install-automation")
def install_automation(
    enable_commit_hook: bool = typer.Option(True, "--enable-commit-hook/--no-commit-hook"),
    enable_project_start: bool = typer.Option(True, "--enable-project-start/--no-project-start"),
    install_global_launcher: bool = typer.Option(True, "--install-global-launcher/--no-global-launcher"),
    create_platform_issues_on_commit: bool = typer.Option(
        False,
        "--create-platform-issues-on-commit/--no-platform-issues-on-commit",
    ),
):
    """Install project-start and commit-reactive AutoPM automation."""
    install_automation_handler(
        get_context(),
        enable_commit_hook=enable_commit_hook,
        enable_project_start=enable_project_start,
        install_global_launcher=install_global_launcher,
        create_platform_issues_on_commit=create_platform_issues_on_commit,
    )


@app.command("session-start")
def session_start(
    project_goal: str | None = typer.Option(None, help="Optional goal for this coding session"),
    copy: bool = typer.Option(False, "--copy", help="Copy the prompt to clipboard"),
    execute: bool = typer.Option(False, "--execute", help="Execute prompt directly with LLM API"),
):
    """Generate a kickoff AI prompt at project/session start."""
    session_start_handler(get_context(), project_goal=project_goal, copy_flag=copy, execute_flag=execute)


@app.command("on-commit")
def on_commit(
    message: str | None = typer.Option(None, help="Commit message override"),
    from_hook: bool = typer.Option(False, "--from-hook", help="Internal flag used by git hook"),
    copy: bool = typer.Option(False, "--copy", help="Copy the prompt to clipboard"),
    execute: bool = typer.Option(False, "--execute", help="Execute prompt directly with LLM API"),
):
    """Generate commit-follow-up AI prompt (used by commit hook)."""
    on_commit_handler(get_context(), message=message, from_hook=from_hook, copy_flag=copy, execute_flag=execute)


@app.command("repo-bootstrap")
def repo_bootstrap(
    create_repo_if_missing: bool = typer.Option(True, "--create-repo-if-missing/--no-create-repo"),
    private_repo: bool = typer.Option(True, "--private-repo/--public-repo"),
    run_reviews: bool = typer.Option(True, "--run-reviews/--skip-reviews"),
    security_dry_run: bool = typer.Option(True, "--security-dry-run/--security-live"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview repository setup without creating resources"),
):
    """Bootstrap GitHub integration and optionally run AutoPM review commands for this repo."""
    repo_bootstrap_handler(
        get_context(),
        create_repo_if_missing=create_repo_if_missing,
        private_repo=private_repo,
        run_reviews=run_reviews,
        security_dry_run=security_dry_run,
        dry_run=dry_run,
    )
