import unittest
from unittest.mock import patch

from config import read_env_file


class ConfigTests(unittest.TestCase):
    @patch("config.Path.read_text", side_effect=PermissionError)
    def test_unreadable_env_file_falls_back_to_defaults(self, _read):
        self.assertEqual(read_env_file("/root/private.env"), {})


if __name__ == "__main__":
    unittest.main()
