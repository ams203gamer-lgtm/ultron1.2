import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import companion


class CompanionFileCommandTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "commands.sqlite3"
        self.db_patch = patch.object(companion, "DB_PATH", self.database)
        self.db_patch.start()

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def test_file_read_result_is_consumed_once(self):
        queued = companion.enqueue_command(
            "read_approved_file", {"path": r"E:\Projects\demo.txt"}
        )
        claimed = companion.claim_next_command()
        self.assertEqual(claimed["id"], queued["command_id"])
        companion.finish_command(queued["command_id"], "completed", "private file contents")

        first_delivery = companion.read_command(queued["command_id"], consume=True)
        second_delivery = companion.read_command(queued["command_id"])
        self.assertEqual(first_delivery["message"], "private file contents")
        self.assertEqual(second_delivery["message"], "")

    def test_rust_is_not_enabled_for_execution_yet(self):
        with self.assertRaises(ValueError):
            companion.enqueue_command(
                "run_approved_code",
                {"path": r"E:\Projects\demo.rs", "language": "rust"},
            )


if __name__ == "__main__":
    unittest.main()
