import json
from pathlib import Path
import subprocess
import sys
import unittest

import taskboard


class BoardTests(unittest.TestCase):
    def test_only_merged_verified_main_counts(self):
        issue = dict(title="[P02] check", state="open", number=1, assignees=["user"])
        pr = dict(issue, number=2, merged_at=None, draft=False, base={"ref":"main"},
                  labels=[{"name":"task:verified"}])
        self.assertEqual(taskboard.progress([issue],[])["P02"][0],25)
        self.assertEqual(taskboard.progress([issue],[pr])["P02"][0],75)
        pr["state"]="closed"
        self.assertEqual(taskboard.progress([], [pr]), {})
        pr["merged_at"]="2026-01-01"
        self.assertEqual(taskboard.progress([], [pr])["P02"][0],100)
        pr["labels"]=[]
        self.assertEqual(taskboard.progress([], [pr])["P02"][0],90)

    def test_top_ten_exclude_unattributed_and_bots(self):
        rows = [dict(type="User",login=f"dev{i}",contributions=i) for i in range(12)]
        rows.extend([{"type":"Anonymous"},{"type":"Bot"}])
        self.assertEqual(taskboard.leaders(rows), [(f"dev{i}",i) for i in range(11,1,-1)])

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
