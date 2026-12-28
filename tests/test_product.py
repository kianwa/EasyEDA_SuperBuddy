"""What a newcomer reads first must stay bound to the data, and an upgrade must never destroy an install."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deploy import FILES, NAME, REPO_ONLY, EXTENSION, install, payload, retire
from superbuddy import VERSION
from superbuddy.common import ROOT, canonical, digest, read
from superbuddy.evaluation import cases, fixture
from superbuddy.explain import CODES, FIELD, explain
from superbuddy.flow import CHECKS, freeze, run, verify
from superbuddy.intent import guard
from superbuddy.picture import MARGIN, wrap


class ProductTests(unittest.TestCase):
    def test_every_finding_has_plain_words(self):
        codes = set(CHECKS)|set(MARGIN)|set(CODES)
        codes |= {p+f for p in ("MISSING_","CONFLICT_","MODEL_MISMATCH_") for f in FIELD}
        for case in cases():
            codes |= set(guard(case["text"],fixture(case)))
        for code in codes:
            title,meaning,action = explain(code)
            self.assertTrue(title and meaning.endswith("。") and action.endswith("。"),code)
        with self.assertRaises(KeyError):
            explain("NOT_A_CODE")

    def test_scope_is_not_a_question(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = cases()[-1]
            out = Path(tmp)/"scope"
            r = run(case["text"],fixture(case),out)
            self.assertEqual((r["state"],case["state"]),("scope","scope"))
            self.assertEqual(read(out/"workflow.json")["next"],"requirements")
            names = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
            self.assertEqual(names,{"request.json","profile.json","workflow.json","receipt.json","REVIEW_HOLD.md",
                                    "preview/summary.svg"})
            self.assertIn("不是四层四线风扇转接板",(out/"REVIEW_HOLD.md").read_text(encoding="utf8"))

    def test_picture_cannot_outlive_its_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = cases()[0]
            out = Path(tmp)/"a"
            r = run(case["text"],fixture(case),out,editable=False)
            self.assertEqual({p.name for p in (out/"preview").iterdir()},{"summary.svg","power.svg","board.svg"})
            card = out/"preview/summary.svg"
            art = card.read_text(encoding="utf8")
            self.assertIn("78.95 mV",art)
            self.assertNotIn("<script",art)
            # Forge a consistent receipt: the hash check passes, the regenerated picture does not.
            card.write_text(art.replace("78.95","12.34"),encoding="utf8",newline="\n")
            receipt = read(out/"receipt.json")
            receipt["files"]["preview/summary.svg"] = digest(card.read_bytes())
            (out/"receipt.json").write_bytes(canonical(receipt))
            with self.assertRaisesRegex(ValueError,"picture differs"):
                verify(out,digest((out/"receipt.json").read_bytes()))
            self.assertNotEqual(r["receipt_sha256"],digest((out/"receipt.json").read_bytes()))

    def test_untrusted_sentence_is_escaped_and_wrapped(self):
        text = "四层四线风扇转接板 <b>&\"x\"</b>，12V，连续4A，启动峰值7A，总压降120mV。"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"a"
            run(text,dict(tool="compare",voltage_V=12,continuous_A=4,peak_A=7,drop_mV=120),out,editable=False)
            art = (out/"preview/summary.svg").read_text(encoding="utf8")
            self.assertIn("&lt;b&gt;&amp;",art)
            self.assertNotIn("<b>",art)
        self.assertEqual(len(wrap("长"*200,35.5,2)),2)
        self.assertTrue(wrap("长"*200,35.5,2)[-1].endswith("…"))

    def test_upgrade_keeps_old_copy_and_refuses_local_edits(self):
        with tempfile.TemporaryDirectory() as tmp, patch("deploy.cache",return_value=Path(tmp)/"cache"):
            dest = Path(tmp).resolve()/"skills"/NAME
            old = {k:v for k,v in payload().items()}
            old["SKILL.md"] += b"\nolder release\n"
            old[EXTENSION] = b"previous connector version"
            with patch("deploy.VERSION","0.9.0"):
                install(dest,old)
            with self.assertRaisesRegex(ValueError,"--upgrade"):
                install(dest,payload())
            version,backup = retire(dest)
            self.assertEqual(version,"0.9.0")
            self.assertFalse(os.path.lexists(dest))
            self.assertTrue((backup/"SKILL.md").read_bytes().endswith(b"older release\n"))
            self.assertEqual(install(dest,payload()),"installed")
            (dest/"SKILL.md").write_text("edited by the user",encoding="utf8")
            with self.assertRaisesRegex(ValueError,"different"):
                retire(dest)
            self.assertEqual((dest/"SKILL.md").read_text(encoding="utf8"),"edited by the user")

    def test_nothing_ships_unlisted_and_figures_are_current(self):
        present = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()
                   and not {".git","__pycache__"}&set(p.relative_to(ROOT).parts)}
        self.assertFalse(present-set(FILES)-set(REPO_ONLY)-{"installed.json",EXTENSION})
        self.assertFalse(set(FILES)-present)
        profile = read(ROOT/"examples/bridge.json")
        for case in cases():
            art = (ROOT/"docs/assets/cases"/(case["id"]+"-summary.svg")).read_text(encoding="utf8")
            self.assertIn(f"v{VERSION} · {freeze(case['text'],fixture(case),profile)[:10]}",art,case["id"])
