import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Handoff(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.spec = self.root/"spec.md"
        self.spec.write_bytes(b"original")

    def call(self, action, *args, project="meter", ok=True):
        tool = Path(__file__).resolve().parents[1]/"memory.py"
        result = subprocess.run([sys.executable,"-B","-X","utf8",tool,action,self.root,
                                 "--project",project,*args],capture_output=True)
        self.assertEqual(result.returncode,0 if ok else 1,result.stderr)
        return json.loads(result.stdout) if result.stdout else {}

    def save(self, host, base, *args, **kw):
        return self.call("save","--base",base,"--harness",host,"--goal","meter",
                         "--constraints","3V","--decisions","wired","--done","review",
                         "--blocked","stock","--next","quote",*args,**kw)

    def test_old_session_cannot_replace_next_handoff(self):
        first = self.save("Devin","new","--track","spec.md")
        base = self.call("resume")["receipt"]
        self.save("Codex",base)
        self.save("Claude",base,ok=False)
        self.assertEqual(self.call("resume")["harness"],"Codex")
        self.assertEqual(self.call("resume","--revision","1"),first)
        self.call("resume",project="other",ok=False)

    def test_evidence_changes_require_review(self):
        first = self.save("A","new","--track","spec.md")
        self.spec.write_bytes(b"revised")
        self.assertEqual(self.call("resume",ok=False)["changed_or_missing"],["spec.md"])
        self.save("B",first["receipt"],ok=False)
        second = self.save("B",first["receipt"],"--reconcile","approved spec change")
        self.assertEqual(second["revision"],2)
        self.assertNotEqual(first["evidence"],second["evidence"])
