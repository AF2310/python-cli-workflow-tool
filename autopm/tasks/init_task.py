import os
from pathlib import Path
from rich.panel import Panel
from rich.prompt import Prompt
from ..context import AutoPMContext

def init_handler(ctx: AutoPMContext):
    ctx.console.print(Panel("[bold green]AutoPM Interactive Setup[/bold green]", expand=False))
    
    github_token = Prompt.ask("Enter your GitHub Token (leave blank to skip)", default="")
    gitlab_token = Prompt.ask("Enter your GitLab Token (leave blank to skip)", default="")
    openai_key = Prompt.ask("Enter your OpenAI API Key (leave blank to skip)", default="")
    
    env_content = ""
    if github_token:
        env_content += f"GITHUB_TOKEN={github_token}\n"
    if gitlab_token:
        env_content += f"GITLAB_TOKEN={gitlab_token}\n"
    if openai_key:
        env_content += f"OPENAI_API_KEY={openai_key}\n"
        
    if env_content:
        env_path = ctx.repo_path / ".env"
        env_path.write_text(env_content, encoding="utf-8")
        ctx.console.print(f"  [green]OK[/green] Wrote settings to {env_path}")
    else:
        ctx.console.print("  [yellow]No tokens provided. Setup skipped.[/yellow]")
