import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console


@dataclass
class AutoPMContext:
    console: Console
    repo_path: Path
    local_repo: object
    data_file: Path
    _repo: object = None
    _gl_project: object = None
    _platforms_initialized: bool = False

    @property
    def repo(self):
        if not self._platforms_initialized:
            self._init_platforms()
        return self._repo

    @property
    def gl_project(self):
        if not self._platforms_initialized:
            self._init_platforms()
        return self._gl_project

    def _init_platforms(self):
        if self._platforms_initialized:
            return
        self._platforms_initialized = True
        
        github_token = _resolve_github_token(self.console)
        gitlab_token = os.getenv("GITLAB_TOKEN")
        gitlab_url = os.getenv("GITLAB_URL", "https://gitlab.com")

        if github_token:
            try:
                from github import Github
                
                gh = Github(github_token)
                try:
                    remote_url = self.local_repo.remotes.origin.url
                    if remote_url.endswith(".git"):
                        remote_url = remote_url[:-4]
                    repo_name = "/".join(remote_url.rstrip("/").split("/")[-2:])
                except Exception:
                    repo_name = f"{self.repo_path.parent.name}/{self.repo_path.name}"

                self._repo = gh.get_repo(repo_name)
                self.console.print(f"[green]OK GitHub connected: {self._repo.full_name}[/green]")
            except Exception as error:
                self.console.print(f"[yellow]Warning: GitHub connection failed ({error}).[/yellow]")

        if gitlab_token:
            try:
                import gitlab as gitlab_lib
                
                gl = gitlab_lib.Gitlab(gitlab_url, private_token=gitlab_token)
                gl.auth()

                try:
                    remote_url = self.local_repo.remotes.origin.url
                    if remote_url.endswith(".git"):
                        remote_url = remote_url[:-4]
                    repo_name = "/".join(remote_url.rstrip("/").split("/")[-2:])
                except Exception:
                    repo_name = f"{self.repo_path.parent.name}/{self.repo_path.name}"

                self._gl_project = gl.projects.get(repo_name)
                self.console.print(f"[green]OK GitLab connected: {self._gl_project.path_with_namespace}[/green]")
            except Exception as error:
                self.console.print(f"[yellow]Warning: GitLab connection failed ({error}).[/yellow]")

        if not github_token and not gitlab_token:
            self.console.print("[bold yellow]Warning: No GITHUB_TOKEN or GITLAB_TOKEN set. Platform features disabled.[/bold yellow]")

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
            console.print("[green]OK GitHub token resolved from gh CLI login.[/green]")
            return token
    except Exception:
        pass

    return None


_context_instance = None

def get_context() -> AutoPMContext:
    global _context_instance
    if _context_instance is not None:
        return _context_instance

    load_dotenv()
    console = Console()
    repo_path = Path.cwd()
    
    try:
        from git import Repo as GitRepo
        local_repo = GitRepo(repo_path, search_parent_directories=True)
    except Exception as error:
        local_repo = None

    data_file = Path.home() / ".auto-pm" / "data.json"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    if not data_file.exists():
        data_file.write_text(json.dumps({"sprints": [], "velocity_history": []}, indent=2), encoding="utf-8")

    _context_instance = AutoPMContext(
        console=console,
        repo_path=repo_path,
        local_repo=local_repo,
        data_file=data_file,
    )
    return _context_instance
