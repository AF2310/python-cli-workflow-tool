from string import Template

DEFAULT_AI_PROMPT_TEMPLATE = Template("""# AI Task Prompt

## Template Version
v3

## Context
- Generated At: $generated_at
- Repo Path: $repo_path
- Branch: $branch
- Active Sprint: $active_sprint
- Task Type: $task_type

### Changed Files Snapshot
$changed_files

## Task Title
$title

## Labels
$labels

## Instructions
You are implementing the following AutoPM task. Work in small, verifiable steps.

$body

## Output Requirements
- Explain assumptions briefly.
- Implement code changes directly.
- Run relevant tests/checks.
- Summarize what changed and any follow-up steps.

## Deliverables Checklist
$deliverables
""")

def load_template(ctx, template_name: str, default_template: Template) -> Template:
    template_path = ctx.repo_path / ".autopm" / "templates" / f"{template_name}.md"
    if template_path.exists():
        try:
            return Template(template_path.read_text(encoding="utf-8"))
        except Exception as e:
            ctx.console.print(f"[yellow]Warning: Failed to load custom template {template_path}: {e}[/yellow]")
    return default_template
