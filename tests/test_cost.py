import tempfile
import unittest
from pathlib import Path

from buddy import execute, parser
from superbuddy import cost, intake
from superbuddy.common import ROOT, canonical, digest, read


class CostTests(unittest.TestCase):
    def setUp(self):
        self.data = read(ROOT/"examples/cost.json")
        self.a,self.b = self.data["options"]

    def test_compare_delivery_not_board_price(self):
        r = cost.compare(self.data)
        self.assertEqual(r["lowest_eligible"],["one-side"])
        self.assertEqual([(o["batch"],o["per_required_good"]) for o in r["options"]],
                         [("402","20.1"),("382","19.1")])
        self.b["fees"]["test"] = "40"
        self.assertEqual(cost.compare(self.data)["lowest_eligible"],["two-side","one-side"])

    def test_moq_and_spares_round_up_only_once_per_sku(self):
        p = self.b["bom"][1]
        p.update(extra=9,unit="0.000005")
        order = cost.compare(self.data)["options"][1]["purchases"]["sensor"]
        self.assertEqual(order,dict(fitted=42,buy=60,excess=18,charge="0.0003"))
        self.b["bom"].append(p)
        with self.assertRaisesRegex(ValueError,"aggregate"):
            cost.compare(self.data)

    def test_unproven_or_unsafe_is_not_a_saving(self):
        self.b["gates"]["electrical"] = "unknown"
        self.b["gates"]["safety"] = "fail"
        r = cost.compare(self.data)
        self.assertEqual(r["eligible"],1)
        self.assertEqual(r["lowest_eligible"],[])
        self.a["yield_bp"] = 9500
        r = cost.compare(self.data)
        self.assertEqual(r["findings"],["NO_ELIGIBLE_BUILD"])
        self.assertEqual(r["options"][0]["estimated_good"],19)
        self.assertIsNone(r["options"][0]["per_required_good"])
        self.assertIn("safety:fail",r["options"][1]["issues"])

    def test_unknown_fees_or_prices_never_count_as_free(self):
        self.b["fees"]["setup"] = None
        self.b["bom"][0]["unit"] = None
        self.b["yield_bp"] = None
        r = cost.compare(self.data)["options"][1]
        self.assertIsNone(r["batch"])
        self.assertEqual(r["missing"],["setup","unit:control"])
        self.assertIn("YIELD_UNKNOWN",r["issues"])
        self.assertIn("PRICE_INCOMPLETE",r["issues"])

    def test_caps_are_inclusive_not_rounded_before_comparison(self):
        self.data["limits"] = dict(batch="402",per_good="19.1")
        self.a["fees"]["pcb"] = "35.000001"
        a,b = cost.compare(self.data)["options"]
        self.assertEqual(a["issues"],["OVER_BATCH","OVER_PER_GOOD"])
        self.assertFalse(b["issues"])
        self.b["fees"]["pcb"] = "75.000001"
        self.assertEqual(cost.compare(self.data)["eligible"],0)

    def test_stale_and_undated_quotes_excluded(self):
        self.data["mode"] = "quote"
        self.a.update(priced="2026-01-01",valid_until="2026-01-14")
        a,b = cost.compare(self.data)["options"]
        self.assertIn("EXPIRED",a["issues"])
        self.assertIn("VALIDITY_UNKNOWN",b["issues"])
        self.b["priced"] = "2026-01-16"
        with self.assertRaisesRegex(ValueError,"future"):
            cost.compare(self.data)

    def test_untrusted_inputs_are_not_authority(self):
        for field,value in [("built",True),("yield_bp",10001),("approved",True),("id",self.a["id"])]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                cost.compare(dict(self.data,options=[self.a,{**self.b,field:value}]))
        for price in [-2,0.1,"NaN","0.1234567","1e2"]:
            self.b["fees"]["tax"] = price
            with self.subTest(price=price),self.assertRaises(ValueError):
                cost.compare(self.data)

    def test_request_and_receipt_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"cost"
            text = "做一块控制器，交付20件，整批预算450元"
            args = ["run",text,"--cost",str(ROOT/"examples/cost.json"),"--out",str(folder)]
            first = execute(parser().parse_args(args))
            result = intake.verify(folder,first["receipt_sha256"])
            self.assertEqual(result["lowest_eligible"],["one-side"])
            self.assertEqual(result["release"],"blocked")
            self.assertIn("19.1",(folder/"REVIEW_HOLD.md").read_text(encoding="utf8"))
            (folder/"cost.json").write_bytes(b"{}")
            receipt = read(folder/"receipt.json")
            receipt["files"]["cost.json"] = digest(b"{}")
            (folder/"receipt.json").write_bytes(canonical(receipt))
            with self.assertRaisesRegex(ValueError,"cost replay"):
                intake.verify(folder,digest(canonical(receipt)))

    def test_revision_does_not_inherit_old_prices(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"first",Path(tmp)/"new"
            base = intake.run("打样",a,project="p",cost=self.data)
            r = intake.run("降本，不动接口",b,project="p",baseline=a,receipt=base["receipt_sha256"])
            self.assertTrue({"budget","quantity"}<=set(r["missing"]))
            self.assertEqual(r["cost_screen"],"NOT_RUN")
            self.assertFalse((b/"cost.json").exists())
