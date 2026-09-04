from datetime import datetime
import json
import re
import subprocess

from .templates import DEFAULT_AI_PROMPT_TEMPLATE, load_template
from .llm_ops import execute_with_llm
from .clipboard_ops import copy_to_clipboard


def _slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower())
    return cleaned.strip("-")[:80] or "task"


def _prompt_directory(ctx):
    prompt_dir = ctx.repo_path / ".autopm" / "prompts"
    prompt_dir.mkdir(parents=True, exist_ok=True)
    return prompt_dir


def _current_sprint_name(ctx) -> str:
    try:
        data = json.loads(ctx.data_file.read_text(encoding="utf-8"))
        active = [s for s in data.get("sprints", []) if s.get("status") == "in-progress"]
        if active:
            return active[-1].get("name", "none")
    except Exception:
        pass
    return "none"


def _git_branch(ctx) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=ctx.repo_path,
            capture_output=True,
            text=True,
            check=True,
            timeout=4,
        )
        branch = result.stdout.strip()
        return branch or "unknown"
    except Exception:
        return "none"


def _changed_files(ctx, max_items: int = 12) -> list[str]:
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain", "--", "."],
            cwd=ctx.repo_path,
            capture_output=True,
            text=True,
            check=True,
            timeout=4,
        )
        lines = [line.rstrip() for line in result.stdout.splitlines() if line.strip()]
        files = []
        for line in lines:
            if len(line) > 3:
                files.append(line[3:])
        ordered = sorted(set(files))
        return ordered[:max_items]
    except Exception:
        return []


def _infer_task_type(title: str, labels: list[str]) -> str:
    lowered = f"{title} {' '.join(labels)}".lower()
    if "security" in lowered or "codeql" in lowered:
        return "security"
    if "checkpoint" in lowered:
        return "checkpoint"
    if "sprint" in lowered:
        return "sprint"
    if "session-start" in lowered:
        return "session-start"
    if "commit-reactive" in lowered or "commit" in lowered:
        return "commit-follow-up"
    return "general"


def _deliverables_for(task_type: str) -> list[str]:
    checklists = {
        "security": [
            "Summarize top risks by severity and likely impact.",
            "List concrete remediation steps with priority order.",
            "Provide verification steps for each remediation.",
        ],
        "sprint": [
            "Break work into small implementable tasks.",
            "Define acceptance criteria for each task.",
            "Propose a commit plan aligned to sprint goal.",
        ],
        "checkpoint": [
            "Report progress against sprint goal.",
            "List blockers and immediate mitigation actions.",
            "Recommend re-plan for remaining capacity.",
        ],
        "session-start": [
            "Propose top 3 coding priorities for this session.",
            "Call out likely technical risks and mitigations.",
            "Provide a small-commit execution sequence.",
        ],
        "commit-follow-up": [
            "Assess regression and test-risk from latest commit.",
            "Recommend the next smallest high-value task.",
            "Suggest a precise follow-up commit message.",
        ],
        "general": [
            "State assumptions and constraints briefly.",
            "Implement with minimal, verifiable steps.",
            "Summarize what changed and what is next.",
        ],
    }
    return checklists.get(task_type, checklists["general"])


def _build_ai_prompt(ctx, title: str, body: str, labels: list[str]) -> str:
    task_type = _infer_task_type(title=title, labels=labels)
    changed = _changed_files(ctx)
    changed_text = "\n".join([f"- {item}" for item in changed]) if changed else "- none"
    labels_text = ", ".join(labels) if labels else "none"
    deliverables = "\n".join([f"- [ ] {item}" for item in _deliverables_for(task_type)])
    
    template = load_template(ctx, "ai_task_prompt", DEFAULT_AI_PROMPT_TEMPLATE)
    return template.safe_substitute(
        generated_at=datetime.now().isoformat(timespec="seconds"),
        repo_path=str(ctx.repo_path),
        branch=_git_branch(ctx),
        active_sprint=_current_sprint_name(ctx),
        task_type=task_type,
        changed_files=changed_text,
        title=title,
        labels=labels_text,
        body=body,
        deliverables=deliverables
    )


def _write_ai_prompt_file(ctx, title: str, body: str, labels: list[str], dry_run: bool, copy_flag: bool = False, execute_flag: bool = False) -> str:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    filename = f"{timestamp}-{_slugify(title)}.prompt.md"
    target_path = _prompt_directory(ctx) / filename

    if dry_run:
        ctx.console.print(f"  [dim][DRY RUN] Would export prompt file: {target_path}[/dim]")
        return str(target_path)

    prompt_text = _build_ai_prompt(ctx=ctx, title=title, body=body, labels=labels)
    target_path.write_text(prompt_text, encoding="utf-8")
    ctx.console.print(f"  [green]OK[/green] AI prompt exported: {target_path}")
    
    if copy_flag:
        copy_to_clipboard(prompt_text, ctx.console)
        
    if execute_flag:
        execute_with_llm(prompt_text, ctx.console)
        
    return str(target_path)


def export_ai_prompt(ctx, title: str, body: str, labels: list[str] | None = None, dry_run: bool = False, copy_flag: bool = False, execute_flag: bool = False) -> str:
    """Public helper to export an AI-ready prompt file."""
    return _write_ai_prompt_file(
        ctx,
        title=title,
        body=body,
        labels=labels or [],
        dry_run=dry_run,
        copy_flag=copy_flag,
        execute_flag=execute_flag,
    )


def create_issue_both_platforms(ctx, title: str, body: str, labels: list | None = None, dry_run: bool = False, copy_flag: bool = False, execute_flag: bool = False):
    labels = labels or []
    result = {"github": None, "gitlab": None, "prompt_file": None}

    result["prompt_file"] = export_ai_prompt(
        ctx,
        title=title,
        body=body,
        labels=labels,
        dry_run=dry_run,
        copy_flag=copy_flag,
        execute_flag=execute_flag,
    )

    if dry_run:
        ctx.console.print(f"  [dim][DRY RUN] Would create issue: {title}[/dim]")
        return result

    if ctx.repo:
        try:
            issue = ctx.repo.create_issue(title=title, body=body, labels=labels)
            result["github"] = issue.number
            ctx.console.print(f"  [green]OK[/green] GitHub issue created: #{issue.number}")
        except Exception as error:
            ctx.console.print(f"  [yellow]GitHub issue creation failed: {error}[/yellow]")

    if ctx.gl_project:
        try:
            issue = ctx.gl_project.issues.create({"title": title, "description": body, "labels": labels})
            result["gitlab"] = issue.iid
            ctx.console.print(f"  [green]OK[/green] GitLab issue created: !{issue.iid}")
        except Exception as error:
            ctx.console.print(f"  [yellow]GitLab issue creation failed: {error}[/yellow]")

    if not ctx.repo and not ctx.gl_project:
        ctx.console.print(f"  [yellow]No platform connected. Issue not created: {title}[/yellow]")

    return result


def create_platform_milestones(ctx, sprint: dict, start, end, dry_run: bool = False):
    if dry_run:
        if ctx.repo:
            ctx.console.print(f"  [dim][DRY RUN] Would create GitHub milestone: {sprint['name']}[/dim]")
        if ctx.gl_project:
            ctx.console.print(f"  [dim][DRY RUN] Would create GitLab milestone: {sprint['name']}[/dim]")
        return

    if ctx.repo:
        try:
            due_on = datetime.combine(end, datetime.min.time())
            m = ctx.repo.create_milestone(
                title=sprint["name"],
                state="open",
                description=sprint["goal"],
                due_on=due_on,
            )
            sprint["github_milestone_number"] = m.number
            ctx.console.print(f"  [green]OK[/green] GitHub milestone: {m.title} (#{m.number})")
        except Exception as error:
            ctx.console.print(f"  [yellow]GitHub milestone failed: {error}[/yellow]")

    if ctx.gl_project:
        try:
            m = ctx.gl_project.milestones.create(
                {
                    "title": sprint["name"],
                    "description": sprint["goal"],
                    "start_date": start.isoformat(),
                    "due_date": end.isoformat(),
                }
            )
            sprint["gitlab_milestone_id"] = m.id
            ctx.console.print(f"  [green]OK[/green] GitLab milestone: {m.title} (due {m.due_date})")
        except Exception as error:
            ctx.console.print(f"  [yellow]GitLab milestone failed: {error}[/yellow]")
