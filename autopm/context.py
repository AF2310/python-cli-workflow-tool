import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from rich.console import Console


@dataclass
class AutoPMContext:
    console: Console
    repo_path: Path
    repo: object
    gl_project: object
    local_repo: object
    data_file: Path

    def platform_status(self) -> tuple[dict, str]:
        status = {"github": self.repo is not None, "gitlab": self.gl_project is not None}
        active = " + ".join([name.upper() for name, ok in status.items() if ok])
        return status, active or "NONE"


def _resolve_github_token(console: Console) -> str | None:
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
        if token:
            console.print("[green]✓ GitHub token resolved from gh CLI login.[/green]")
            return token
    except Exception:
        pass

    return None


def init_context() -> AutoPMContext:
    load_dotenv()
    console = Console()
    repo_path = Path.cwd()

    github_token = _resolve_github_token(console)
    gitlab_token = os.getenv("GITLAB_TOKEN")
    gitlab_url = os.getenv("GITLAB_URL", "https://gitlab.com")

    repo = None
    gl_project = None
    local_repo = None

    if github_token:
        try:
            from github import Github
            from git import Repo as GitRepo

            gh = Github(github_token)
            try:
                local = GitRepo(repo_path, search_parent_directories=True)
                remote_url = local.remotes.origin.url
                if remote_url.endswith(".git"):
                    remote_url = remote_url[:-4]
                repo_name = "/".join(remote_url.rstrip("/").split("/")[-2:])
            except Exception:
                repo_name = f"{repo_path.parent.name}/{repo_path.name}"

            repo = gh.get_repo(repo_name)
            console.print(f"[green]✓ GitHub connected: {repo.full_name}[/green]")
        except Exception as error:
            console.print(f"[yellow]Warning: GitHub connection failed ({error}).[/yellow]")

    if gitlab_token:
        try:
            import gitlab as gitlab_lib
            from git import Repo as GitRepo

            gl = gitlab_lib.Gitlab(gitlab_url, private_token=gitlab_token)
            gl.auth()

            try:
                local = GitRepo(repo_path, search_parent_directories=True)
                remote_url = local.remotes.origin.url
                if remote_url.endswith(".git"):
                    remote_url = remote_url[:-4]
                repo_name = "/".join(remote_url.rstrip("/").split("/")[-2:])
            except Exception:
                repo_name = f"{repo_path.parent.name}/{repo_path.name}"

            gl_project = gl.projects.get(repo_name)
            console.print(f"[green]✓ GitLab connected: {gl_project.path_with_namespace}[/green]")
        except Exception as error:
            console.print(f"[yellow]Warning: GitLab connection failed ({error}).[/yellow]")

    if not github_token and not gitlab_token:
        console.print("[bold yellow]Warning: No GITHUB_TOKEN or GITLAB_TOKEN set. Platform features disabled.[/bold yellow]")

    try:
        from git import Repo as GitRepo

        local_repo = GitRepo(repo_path, search_parent_directories=True)
    except Exception:
        local_repo = None

    data_file = Path.home() / ".auto-pm" / "data.json"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    if not data_file.exists():
        data_file.write_text(json.dumps({"sprints": [], "velocity_history": []}, indent=2), encoding="utf-8")

    return AutoPMContext(
        console=console,
        repo_path=repo_path,
        repo=repo,
        gl_project=gl_project,
        local_repo=local_repo,
        data_file=data_file,
    )
