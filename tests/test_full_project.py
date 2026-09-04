import os
import tempfile
import subprocess
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
from rich.console import Console

from autopm.context import AutoPMContext
from autopm.tasks.init_task import init_handler
from autopm.tasks.sprint_task import plan_sprint_handler
from autopm.tasks.automation_task import session_start_handler
from autopm.tasks.dashboard_task import dashboard_handler
from autopm.tasks.standup_task import retrospective_handler

class TestFullProjectIntegration(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo_path = Path(self.temp_dir.name)
        
        # Initialize a bare git repository
        subprocess.run(["git", "init"], cwd=self.repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=self.repo_path, check=True, capture_output=True)
        
        # Write a dummy file and commit it so we have a commit history
        (self.repo_path / "main.py").write_text("print('hello')", encoding="utf-8")
        subprocess.run(["git", "add", "main.py"], cwd=self.repo_path, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=self.repo_path, check=True, capture_output=True)

        self.ctx = AutoPMContext(
            console=Console(force_terminal=True),
            repo_path=self.repo_path,
            local_repo=None, # Will be lazily loaded
            data_file=self.repo_path / ".autopm" / "data.json"
        )
        # Ensure .autopm directory exists
        (self.repo_path / ".autopm").mkdir(exist_ok=True)

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch('autopm.tasks.init_task.Prompt.ask')
    def test_full_lifecycle(self, mock_ask):
        # 1. Test init_handler
        mock_ask.side_effect = ["mock_gh_token", "mock_gl_token", "mock_openai_key"]
        init_handler(self.ctx)
        
        env_path = self.repo_path / ".env"
        self.assertTrue(env_path.exists(), ".env file was not created")
        env_content = env_path.read_text(encoding="utf-8")
        self.assertIn("GITHUB_TOKEN=mock_gh_token", env_content)

        # 2. Test plan_sprint_handler
        # We need to mock platform calls if any, but since we are unauthenticated it should gracefully fallback
        # Let's run it with dry_run=True to avoid network calls
        plan_sprint_handler(
            self.ctx,
            length=14,
            goal="Integration Test Sprint",
            auto_milestones=False,
            auto_planning=False,
            auto_checkpoints=False,
            run_security_review=False,
            dry_run=False,
            security_review_callback=lambda *args, **kwargs: None
        )
        
        data_json = self.repo_path / ".autopm" / "data.json"
        self.assertTrue(data_json.exists(), "data.json was not created")
        
        # 3. Test session_start_handler
        # This should generate a prompt file
        session_start_handler(self.ctx, project_goal="Kickoff", copy_flag=False, execute_flag=False)
        prompts_dir = self.repo_path / ".autopm" / "prompts"
        self.assertTrue(prompts_dir.exists(), "Prompts directory was not created")
        prompt_files = list(prompts_dir.glob("*.prompt.md"))
        self.assertTrue(len(prompt_files) > 0, "No prompt file generated")

        # 4. Test dashboard_handler
        # Just ensure it runs without throwing exceptions
        try:
            dashboard_handler(self.ctx)
        except Exception as e:
            self.fail(f"dashboard_handler raised an exception: {e}")

        # 5. Test retrospective_handler
        retrospective_handler(self.ctx)
        import json
        data = json.loads(data_json.read_text(encoding="utf-8"))
        self.assertEqual(data["sprints"][-1]["status"], "completed")

if __name__ == '__main__':
    main()
