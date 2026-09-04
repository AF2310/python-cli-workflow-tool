import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

from rich.panel import Panel

from ..platform_ops import create_issue_both_platforms, export_ai_prompt
from ..tasks.security_task import security_review_handler
from ..tasks.standup_task import daily_standup_handler, personal_sm_handler, sprint_summary_handler
from ..storage import get_current_sprint, load_data
from ..context import AutoPMContext


AUTOMATION_CONFIG_PATH = Path(".autopm") / "automation.json"


def _automation_config_file(ctx) -> Path:
    path = ctx.repo_path / AUTOMATION_CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _load_automation_config(ctx) -> dict:
    config_file = _automation_config_file(ctx)
    if not config_file.exists():
        return {
            "enabled": False,
            "react_to_commits": True,
            "create_platform_issues_on_commit": False,
            "run_start_session": True,
        }
    try:
        return json.loads(config_file.read_text(encoding="utf-8"))
    except Exception:
        return {
            "enabled": False,
            "react_to_commits": True,
            "create_platform_issues_on_commit": False,
            "run_start_session": True,
        }


def _save_automation_config(ctx, config: dict) -> None:
    config_file = _automation_config_file(ctx)
    config_file.write_text(json.dumps(config, indent=2), encoding="utf-8")


def _write_post_commit_hook(ctx) -> None:
    if not ctx.local_repo:
        ctx.console.print("[yellow]No git repository detected, skipped commit hook installation.[/yellow]")
        return

    git_dir = Path(ctx.local_repo.git_dir)
    if not git_dir.exists():
        ctx.console.print(f"[yellow]Git directory not found at {git_dir}, skipped commit hook installation.[/yellow]")
        return

    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)

    sh_hook = hooks_dir / "post-commit"
    sh_content = """#!/bin/sh
msg=$(git log -1 --pretty=%s)
repo_root=$(git rev-parse --show-toplevel 2>/dev/null)
if [ -z "$repo_root" ]; then
    exit 0
fi
py "$repo_root/auto_pm.py" on-commit --message "$msg" --from-hook
"""
    sh_hook.write_text(sh_content, encoding="utf-8")

    bat_hook = hooks_dir / "post-commit.bat"
    bat_content = """@echo off
for /f "delims=" %%r in ('git rev-parse --show-toplevel 2^>nul') do set REPO_ROOT=%%r
if "%REPO_ROOT%"=="" exit /b 0
for /f "delims=" %%i in ('git log -1 --pretty^=%%s') do set COMMIT_MSG=%%i
py "%REPO_ROOT%\auto_pm.py" on-commit --message "%COMMIT_MSG%" --from-hook
"""
    bat_hook.write_text(bat_content, encoding="utf-8")

    ctx.console.print(f"[green]OK Commit hooks installed: {sh_hook} and {bat_hook}[/green]")


def _write_startup_scripts(ctx) -> None:
    autopm_dir = ctx.repo_path / ".autopm"
    autopm_dir.mkdir(parents=True, exist_ok=True)

    cmd_script = autopm_dir / "start_project.cmd"
    cmd_script.write_text(
        """@echo off
set SCRIPT_DIR=%~dp0
set PROJECT_ROOT=%SCRIPT_DIR%..
py "%PROJECT_ROOT%\\auto_pm.py" session-start
""",
        encoding="utf-8",
    )

    sh_script = autopm_dir / "start_project.sh"
    sh_script.write_text(
        """#!/bin/sh
script_dir="$(cd "$(dirname "$0")" && pwd)"
project_root="$(cd "$script_dir/.." && pwd)"
py "$project_root/auto_pm.py" session-start
""",
        encoding="utf-8",
    )

    ctx.console.print(f"[green]OK Startup scripts created: {cmd_script} and {sh_script}[/green]")


def _write_global_launcher(ctx) -> Path:
    bin_dir = Path.home() / ".autopm" / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)

    launcher_cmd = bin_dir / "autopm.cmd"
    launcher_cmd.write_text(
        """@echo off
setlocal EnableDelayedExpansion
set "AUTOPM_SCRIPT="

if not "%AUTOPM_HOME%"=="" if exist "%AUTOPM_HOME%\\auto_pm.py" set "AUTOPM_SCRIPT=%AUTOPM_HOME%\\auto_pm.py"

if "%AUTOPM_SCRIPT%"=="" (
    for /f "delims=" %%r in ('git rev-parse --show-toplevel 2^>nul') do (
        if exist "%%r\\auto_pm.py" set "AUTOPM_SCRIPT=%%r\\auto_pm.py"
    )
)

if "%AUTOPM_SCRIPT%"=="" (
    set "SEARCH_DIR=%CD%"
    :search_up
    if exist "!SEARCH_DIR!\\auto_pm.py" (
        set "AUTOPM_SCRIPT=!SEARCH_DIR!\\auto_pm.py"
        goto run
    )
    for %%d in ("!SEARCH_DIR!\\..") do set "NEXT_DIR=%%~fd"
    if /I "!NEXT_DIR!"=="!SEARCH_DIR!" goto run
    set "SEARCH_DIR=!NEXT_DIR!"
    goto search_up
)

:run
if "%AUTOPM_SCRIPT%"=="" (
    echo Could not locate auto_pm.py.
    echo Set AUTOPM_HOME to your project root or run inside the project tree.
    exit /b 1
)

py "%AUTOPM_SCRIPT%" %*
""",
        encoding="utf-8",
    )

    launcher_sh = bin_dir / "autopm"
    launcher_sh.write_text(
        """#!/bin/sh
AUTOPM_SCRIPT=""

if [ -n "$AUTOPM_HOME" ] && [ -f "$AUTOPM_HOME/auto_pm.py" ]; then
    AUTOPM_SCRIPT="$AUTOPM_HOME/auto_pm.py"
fi

if [ -z "$AUTOPM_SCRIPT" ]; then
    search="$PWD"
    while [ "$search" != "/" ]; do
        if [ -f "$search/auto_pm.py" ]; then
            AUTOPM_SCRIPT="$search/auto_pm.py"
            break
        fi
        search="$(dirname "$search")"
    done
fi

if [ -z "$AUTOPM_SCRIPT" ]; then
    root="$(git rev-parse --show-toplevel 2>/dev/null)"
    if [ -n "$root" ] && [ -f "$root/auto_pm.py" ]; then
        AUTOPM_SCRIPT="$root/auto_pm.py"
    fi
fi

if [ -z "$AUTOPM_SCRIPT" ]; then
    echo "Could not locate auto_pm.py. Set AUTOPM_HOME to your project root or run inside the project tree."
    exit 1
fi

py "$AUTOPM_SCRIPT" "$@"
""",
        encoding="utf-8",
    )

    return launcher_cmd


def install_automation_handler(
    ctx: AutoPMContext,
    enable_commit_hook: bool,
    enable_project_start: bool,
    install_global_launcher: bool,
    create_platform_issues_on_commit: bool,
):
    """Install automation hooks for project-start and commit-reactive behavior."""
    ctx.console.print(Panel("[bold green]AutoPM Automation Setup[/bold green]", expand=False))

    config = {
        "enabled": True,
        "react_to_commits": enable_commit_hook,
        "create_platform_issues_on_commit": create_platform_issues_on_commit,
        "run_start_session": enable_project_start,
        "installed_at": datetime.now().isoformat(),
    }
    _save_automation_config(ctx, config)

    if enable_commit_hook:
        _write_post_commit_hook(ctx)

    if enable_project_start:
        _write_startup_scripts(ctx)

    if install_global_launcher:
        launcher_cmd = _write_global_launcher(ctx)
        ctx.console.print(f"[green]OK Global launcher created: {launcher_cmd}[/green]")
        ctx.console.print("Add %USERPROFILE%\\.autopm\\bin to PATH, then run: autopm --help")
        ctx.console.print("For running outside the project tree: set \"AUTOPM_HOME=<project_root>\"")

    ctx.console.print("[green]Automation enabled.[/green]")
    ctx.console.print("Use [bold].autopm/start_project.cmd[/bold] to begin each coding session.")


def session_start_handler(ctx: AutoPMContext, project_goal: str | None, copy_flag: bool = False, execute_flag: bool = False):
    """Run startup automation so AutoPM cooperates from the start of a coding session."""
    ctx.console.print(Panel("[bold blue]AutoPM Session Start[/bold blue]", expand=False))

    data = load_data(ctx)
    sprint = get_current_sprint(data)

    if sprint:
        sprint_summary = f"Active sprint: {sprint['name']} ({sprint['start']} -> {sprint['end']})"
    else:
        sprint_summary = "No active sprint yet. Consider running auto-sprint."

    objective = project_goal.strip() if project_goal and project_goal.strip() else "Build high-impact increment with clean tests and security checks"

    prompt_body = f"""Session kickoff for project {ctx.repo_path.name}.

Current status:
- {sprint_summary}

Session objective:
- {objective}

Please:
1. Propose top 3 coding priorities for this session.
2. Identify likely risks and quick mitigations.
3. Recommend a commit plan with 2-4 small commits.
"""

    export_ai_prompt(
        ctx,
        title="[Session Start] Coding Plan",
        body=prompt_body,
        labels=["session-start", "ai-task"],
        copy_flag=copy_flag,
        execute_flag=execute_flag,
    )

    ctx.console.print("[green]Session-start AI prompt generated.[/green]")


def on_commit_handler(ctx: AutoPMContext, message: str | None, from_hook: bool, copy_flag: bool = False, execute_flag: bool = False):
    """React to each commit by creating an AI follow-up prompt, optionally platform issues."""
    config = _load_automation_config(ctx)
    if not config.get("enabled") or not config.get("react_to_commits"):
        if not from_hook:
            ctx.console.print("[yellow]Commit automation is disabled. Run install-automation first.[/yellow]")
        return

    commit_message = message or "(no commit message provided)"
    prompt_title = f"[Commit Follow-up] {commit_message[:80]}"
    prompt_body = f"""A new commit was made.

Commit message:
{commit_message}

Please provide:
1. Quick risk review (tests, regressions, security).
2. Suggested next small task.
3. Suggested follow-up commit message.
"""

    export_ai_prompt(
        ctx,
        title=prompt_title,
        body=prompt_body,
        labels=["commit-reactive", "ai-task"],
        copy_flag=copy_flag,
        execute_flag=execute_flag,
    )

    if config.get("create_platform_issues_on_commit"):
        create_issue_both_platforms(
            ctx,
            title=prompt_title,
            body=prompt_body,
            labels=["commit-reactive", "ai-task"],
            dry_run=False,
            copy_flag=copy_flag,
            execute_flag=execute_flag,
        )

    if not from_hook:
        ctx.console.print("[green]Commit reaction completed.[/green]")


def _resolve_github_token() -> str | None:
    token = os.getenv("GITHUB_TOKEN")
    if token:
        return token

    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        token = result.stdout.strip()
        return token or None
    except Exception:
        return None


def _ensure_origin_remote(ctx, clone_url: str, dry_run: bool) -> None:
    if not ctx.local_repo:
        return

    try:
        _ = ctx.local_repo.remotes.origin
    except Exception:
        if dry_run:
            ctx.console.print(f"[dim][DRY RUN] Would add git remote origin {clone_url}[/dim]")
            return
        ctx.local_repo.create_remote("origin", clone_url)
        ctx.console.print(f"[green]OK Added git remote origin: {clone_url}[/green]")


def repo_bootstrap_handler(
    ctx: AutoPMContext,
    create_repo_if_missing: bool,
    private_repo: bool,
    run_reviews: bool,
    security_dry_run: bool,
    dry_run: bool,
):
    """Bootstrap GitHub integration and optionally run review commands in the current repo."""
    ctx.console.print(Panel("[bold green]AutoPM Repo Bootstrap[/bold green]", expand=False))

    if not ctx.local_repo:
        ctx.console.print("[red]No local git repository detected in current folder tree.[/red]")
        return

    token = _resolve_github_token()
    if not token:
        ctx.console.print("[yellow]GitHub token not available.[/yellow]")
        ctx.console.print("Cannot auto-generate a GitHub token. Use one of:")
        ctx.console.print("- setx GITHUB_TOKEN \"<your_token>\"")
        ctx.console.print("- gh auth login")
    elif not ctx.repo and create_repo_if_missing:
        repo_name = ctx.repo_path.name
        try:
            from github import Github

            gh = Github(token)
            user = gh.get_user()
            full_name = f"{user.login}/{repo_name}"

            if dry_run:
                ctx.console.print(f"[dim][DRY RUN] Would ensure GitHub repo exists: {full_name}[/dim]")
            else:
                try:
                    repo = gh.get_repo(full_name)
                    ctx.console.print(f"[green]OK GitHub repo exists: {repo.full_name}[/green]")
                except Exception:
                    repo = user.create_repo(name=repo_name, private=private_repo, auto_init=False)
                    ctx.console.print(f"[green]OK Created GitHub repo: {repo.full_name}[/green]")

                _ensure_origin_remote(ctx, repo.clone_url, dry_run=False)
                ctx.console.print("Run `git push -u origin <branch>` to publish local commits.")
        except Exception as error:
            ctx.console.print(f"[yellow]GitHub bootstrap failed: {error}[/yellow]")

    if run_reviews:
        ctx.console.print("\n[bold]Running review commands...[/bold]")
        daily_standup_handler(ctx)
        personal_sm_handler(ctx, top_n_commits=5, include_security=True)
        sprint_summary_handler(ctx, include_planning=True)
        security_review_handler(ctx, dry_run=security_dry_run or dry_run)


def status_automation_handler(ctx: AutoPMContext):
    """Check the status of AutoPM commit hooks in the local repository."""
    ctx.console.print(Panel("[bold cyan]AutoPM Hooks Status[/bold cyan]", expand=False))
    if not ctx.local_repo:
        ctx.console.print("[yellow]No local git repository found.[/yellow]")
        return
        
    sh_hook = ctx.repo_path / ".git" / "hooks" / "post-commit"
    bat_hook = ctx.repo_path / ".git" / "hooks" / "post-commit.bat"
    
    sh_exists = sh_hook.exists()
    bat_exists = bat_hook.exists()
    
    ctx.console.print(f"Bash post-commit hook: {'[green]Installed[/green]' if sh_exists else '[yellow]Not installed[/yellow]'}")
    ctx.console.print(f"Batch post-commit hook: {'[green]Installed[/green]' if bat_exists else '[yellow]Not installed[/yellow]'}")


def uninstall_automation_handler(ctx: AutoPMContext):
    """Remove AutoPM commit hooks from the local repository."""
    ctx.console.print(Panel("[bold yellow]AutoPM Hooks Uninstall[/bold yellow]", expand=False))
    if not ctx.local_repo:
        ctx.console.print("[yellow]No local git repository found.[/yellow]")
        return
        
    sh_hook = ctx.repo_path / ".git" / "hooks" / "post-commit"
    bat_hook = ctx.repo_path / ".git" / "hooks" / "post-commit.bat"
    
    removed_any = False
    if sh_hook.exists():
        sh_hook.unlink()
        ctx.console.print("  [green]OK[/green] Removed bash post-commit hook.")
        removed_any = True
        
    if bat_hook.exists():
        bat_hook.unlink()
        ctx.console.print("  [green]OK[/green] Removed batch post-commit hook.")
        removed_any = True
        
    if not removed_any:
        ctx.console.print("  [yellow]No AutoPM hooks were found.[/yellow]")
