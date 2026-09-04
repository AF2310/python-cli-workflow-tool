import unittest
import tempfile
from pathlib import Path
from autopm.storage import load_data, save_data, get_velocity
from autopm.context import AutoPMContext
from rich.console import Console

class TestStorage(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.temp_dir.name)
        self.data_file = self.tmp_path / "data.json"
        
        self.ctx = AutoPMContext(
            console=Console(),
            repo_path=self.tmp_path,
            local_repo=None,
            data_file=self.data_file
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_load_data_not_found(self):
        # data_file does not exist yet
        data = load_data(self.ctx)
        self.assertEqual(data, {"sprints": [], "velocity_history": []})

    def test_load_data_invalid_json(self):
        self.data_file.write_text("{invalid json", encoding="utf-8")
        data = load_data(self.ctx)
        self.assertEqual(data, {"sprints": [], "velocity_history": []})

    def test_save_and_load_data(self):
        test_data = {"sprints": [{"name": "Sprint 1", "status": "in-progress"}], "velocity_history": [10, 20]}
        save_data(self.ctx, test_data)
        
        loaded = load_data(self.ctx)
        self.assertEqual(loaded, test_data)

    def test_get_velocity_with_history(self):
        save_data(self.ctx, {"velocity_history": [10, 20, 30, 40]})
        self.assertEqual(get_velocity(self.ctx), 25) # (10+20+30+40)/4

    def test_get_velocity_no_history(self):
        save_data(self.ctx, {})
        self.assertEqual(get_velocity(self.ctx), 20)

if __name__ == "__main__":
    unittest.main()
