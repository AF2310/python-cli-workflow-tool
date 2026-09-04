import unittest
from typer.testing import CliRunner
from autopm.cli import app

class TestCli(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()

    def test_cli_help(self):
        """Ensure that the CLI loads and prints help without crashing or side-effects."""
        result = self.runner.invoke(app, ["--help"])
        self.assertEqual(result.exit_code, 0)
        self.assertIn("AutoPM", result.stdout)
        self.assertIn("AI Coding Agent", result.stdout)

if __name__ == "__main__":
    unittest.main()
