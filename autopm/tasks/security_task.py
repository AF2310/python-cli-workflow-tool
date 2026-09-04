import json
from collections import Counter
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from rich.panel import Panel
from rich.table import Table

from ..platform_ops import create_issue_both_platforms
from ..context import AutoPMContext


def write_full_ci_cd(ctx: AutoPMContext, dry_run: bool = False):
    workflow_dir = ctx.repo_path / ".github" / "workflows"
    path = workflow_dir / "ci-cd.yml"
    content = """name: AutoPM CI/CD + Full Security Review

on:
    push:
        branches: [ main, develop ]
    pull_request:
        branches: [ main, develop ]

jobs:
    security-and-ci:
        runs-on: ubuntu-latest
        permissions:
            contents: read
            security-events: write
            actions: read
        steps:
            - uses: actions/checkout@v4
            - name: Setup environment
              uses: actions/setup-node@v4
              with:
                node-version: 20
            - name: Install dependencies
              run: npm ci
            - name: Dependency Review
              uses: actions/dependency-review-action@v4
            - name: Initialize CodeQL
              uses: github/codeql-action/init@v3
              with:
                languages: javascript
            - name: Perform CodeQL Analysis
              uses: github/codeql-action/analyze@v3
"""

    if dry_run:
        ctx.console.print(f"[dim][DRY RUN] Would write workflow: {path}[/dim]")
        return

    workflow_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    ctx.console.print(f"[green]✅ Workflow created: {path}[/green]")


def fetch_code_scanning_alerts(ctx: AutoPMContext, state: str = "open", ref: str | None = None) -> list:
    token = None
    try:
        import os

        token = os.getenv("GITHUB_TOKEN")
    except Exception:
        token = None

    if not ctx.repo or not token:
        return []

    params = {"state": state, "per_page": 100}
    if ref:
        params["ref"] = ref

    url = f"https://api.github.com/repos/{ctx.repo.full_name}/code-scanning/alerts?{urlencode(params)}"
    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, Exception):
        return []


def summarize_alert_severity(alerts: list[dict]) -> Counter:
    counts = Counter()
    for alert in alerts:
        rule = alert.get("rule") or {}
        severity = (rule.get("security_severity_level") or rule.get("severity") or "unknown").lower()
        counts[severity] += 1
    return counts


def security_review_handler(ctx: AutoPMContext, dry_run: bool):
    """Create security review issue(s) and ensure workflow file exists."""
    ctx.console.print(Panel("[bold red]AutoPM Security Review[/bold red]", expand=False))

    if not ctx.repo and not ctx.gl_project:
        ctx.console.print("[yellow]No platform connected. Will export AI prompt only.[/yellow]")

    write_full_ci_cd(ctx, dry_run=dry_run)

    body = """**AutoPM Security Review Task for AI Coding Agent**

Please perform a comprehensive security review.

Required:
- CodeQL, Secret Scanning, Dependency scanning
- OWASP Top 10 checks
- Actionable remediation plan"""

    create_issue_both_platforms(
        ctx,
        title="[Security] Full Automated Security Review",
        body=body,
        labels=["security", "ai-task", "sprint"],
        dry_run=dry_run,
    )


def codeql_status_handler(ctx: AutoPMContext, state: str, ref: str | None):
    """Render a CodeQL alert summary table."""
    ctx.console.print(Panel("[bold red]CodeQL Status[/bold red]", expand=False))

    valid = {"open", "closed", "dismissed", "fixed", "all"}
    if state not in valid:
        ctx.console.print(f"[red]Invalid state. Use: {', '.join(sorted(valid))}[/red]")
        return

    if not ctx.repo:
        ctx.console.print("[red]GitHub repo not connected.[/red]")
        return

    alerts = fetch_code_scanning_alerts(ctx, state=state, ref=ref)
    if not alerts:
        ctx.console.print("[green]No CodeQL alerts found for current filter.[/green]")
        return

    counts = summarize_alert_severity(alerts)
    table = Table(title=f"CodeQL Alerts ({state})")
    table.add_column("Severity")
    table.add_column("Count", justify="right")
    for level in ["critical", "high", "medium", "low", "warning", "note", "error", "unknown"]:
        if level in counts:
            table.add_row(level.capitalize(), str(counts[level]))
    ctx.console.print(table)

    sample = Table(title="Top Alerts (up to 10)")
    sample.add_column("Rule")
    sample.add_column("Severity")
    sample.add_column("State")
    for alert in alerts[:10]:
        rule = alert.get("rule") or {}
        sample.add_row(
            rule.get("id", "unknown"),
            (rule.get("security_severity_level") or rule.get("severity") or "unknown").lower(),
            alert.get("state", "unknown"),
        )
    ctx.console.print(sample)
