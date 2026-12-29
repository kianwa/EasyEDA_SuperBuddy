import json
from pathlib import Path
import subprocess
import sys
import unittest

import taskboard


class BoardTests(unittest.TestCase):
    def test_legacy_ids(self):
        items = taskboard.cards()
        self.assertEqual(items["T01"]["capability"], "A02")
        self.assertEqual(items["T01-01"]["capability"], "T01")
        self.assertEqual(items["P02"]["capability"], "A04")

    def test_no_matching_tasks(self):
        out = subprocess.check_output([sys.executable, "-B", "-X", "utf8",
            str(Path(taskboard.__file__)), "--capability", "T09", "--env", "EDA",
            "--exclude", "E01", "--next"])
        result = json.loads(out)
        self.assertEqual(result["action"], "TRIAGE")
        self.assertEqual(result["tasks"], [])
        self.assertFalse(result["publish"])
