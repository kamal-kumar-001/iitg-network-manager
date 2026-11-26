import unittest
from unittest.mock import patch

import main


class MainTests(unittest.TestCase):
    @patch("sys.argv", ["main.py", "authenticate"])
    @patch("main.authenticate_from_systemd", side_effect=RuntimeError("SENTINEL_SECRET"))
    def test_auth_failure_log_redacts_exception_message(self, _auth):
        with self.assertLogs(level="ERROR") as captured:
            result = main.main()
        self.assertEqual(result, 1)
        self.assertNotIn("SENTINEL_SECRET", " ".join(captured.output))
        self.assertIn("RuntimeError", " ".join(captured.output))


if __name__ == "__main__":
    unittest.main()
