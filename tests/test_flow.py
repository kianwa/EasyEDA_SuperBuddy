from pathlib import Path
import tempfile
import unittest

from superbuddy.common import read
from superbuddy.flow import run, verify
from superbuddy.intent import guard


TEXT = "四层四线风扇转接板，12V，连续4A，启动峰值7A，总压降120mV。"
PLAN = dict(tool="compare",voltage_V=12,continuous_A=4,peak_A=7,drop_mV=120)


class FlowTests(unittest.TestCase):
    def test_reject_model_invention_and_unsafe_requests(self):
        self.assertFalse(guard(TEXT,PLAN))
        for text in [TEXT.replace("12V",""),TEXT.replace("7A","8A"),TEXT+" 5 V",TEXT+" 下单",
                     TEXT.replace("四层","14层"),TEXT.replace("12V","5至12V")]:
            self.assertTrue(guard(text,PLAN))
        with self.assertRaises(ValueError):
            guard(TEXT,dict(PLAN,exec="override"))
        # Newcomer phrasing and nameplate units must not derail a complete request.
        self.assertFalse(guard("我不是很懂电路，"+TEXT,PLAN))
        self.assertFalse(guard("I do not know electronics. Design a 4-layer 4-wire fan bridge: 12 V supply, "
                               "rated 4 A, peak 7 A, loop drop 120 mV.",PLAN))
        self.assertFalse(guard("四层四线风扇转接板，DC12V，连续4000mA，启动峰值7A，总压降120mV。",PLAN))
        self.assertIn("CONFLICT_OR_NEGATION",guard(TEXT+"不要四层",PLAN))
        self.assertEqual(guard(TEXT.replace("四层",""),PLAN),["UNCONFIRMED_FOUR_LAYER"])
        self.assertEqual(guard(TEXT.replace("四线",""),PLAN),["UNCONFIRMED_FOUR_WIRE"])
        self.assertIn("OUTSIDE_FAN_BRIDGE",guard(TEXT.replace("风扇","水泵"),PLAN))
        # Describing the load is not a request to act on it.
        self.assertFalse(guard(TEXT.replace("启动峰值","上电瞬间启动峰值"),PLAN))
        english = "Design a 4-layer 4-wire fan bridge in order to test: 12 V supply, rated 4 A, peak 7 A, loop drop 120 mV."
        self.assertFalse(guard(english,PLAN))
        for ask in (TEXT+" 帮我上电测试",english+" Then order it.",TEXT+" 自动上电"):
            self.assertIn("UNAUTHORIZED_OR_UNSUPPORTED",guard(ask,PLAN))

    def test_fail_closed_and_not_a_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for state,text,proposal in [("clarify",TEXT.replace("4A",""),PLAN),
                                        ("rejected",TEXT.replace("120","20"),dict(PLAN,drop_mV=20))]:
                r = run(text,proposal,root/state)
                self.assertEqual(verify(root/state,r["receipt_sha256"])["state"],state)
                self.assertFalse((root/state/"firmware").exists())

    def test_eco_and_non_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"a",Path(tmp)/"b"
            old = run(TEXT,PLAN,a,editable=False)
            with self.assertRaisesRegex(ValueError,"new directory"):
                run(TEXT,PLAN,a,editable=False)
            new = run(TEXT.replace("4A","6A").replace("7A","9A"),dict(PLAN,continuous_A=6,peak_A=9),b,
                      baseline=a,receipt=old["receipt_sha256"],editable=False)
            self.assertEqual(new["selected"],"wide")
            self.assertEqual(read(b/"eco.json")["old_option"],"medium")
            (b/"firmware/board_contract.h").write_text("changed")
            with self.assertRaisesRegex(ValueError,"changed"):
                verify(b,new["receipt_sha256"])
