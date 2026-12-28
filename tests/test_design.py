import copy
from pathlib import Path
import tempfile
import unittest

from superbuddy.common import ROOT, read
from superbuddy.firmware import contract
from superbuddy.power import compare, geometry
from superbuddy.project import emit, inspect, terminals
from superbuddy.runtime import doctor


DATA = read(ROOT/"examples/bridge.json")
GOAL = dict(voltage_V=12,continuous_A=4,peak_A=7,drop_mV=120)


class EngineeringTests(unittest.TestCase):
    def test_positive_slack_only(self):
        run = compare(GOAL, DATA)
        self.assertEqual(run["selected"],"medium")
        self.assertIn("via_A",run["candidates"][0]["findings"])
        self.assertIsNone(compare(dict(GOAL,drop_mV=run["candidates"][-1]["drop_mV"]),DATA)["selected"])
        self.assertIsNone(compare(GOAL,dict(DATA,contact_continuous_A=4))["selected"])

    def test_both_rails_and_hot_vias(self):
        c = compare(GOAL,DATA)["candidates"][1]
        self.assertAlmostEqual(4,c["contacts_mohm"])
        self.assertAlmostEqual(c["loop_mohm"],4+sum(p["one_open_per_bank"]["mohm"] for p in c["paths"]))
        for path in c["paths"]:
            self.assertGreater(path["one_open_per_bank"]["mohm"],path["nominal"]["mohm"])
            self.assertAlmostEqual(sum(path["nominal"]["layer_A"].values()),7)
        self.assertGreater(c["loop_mohm"],compare(GOAL,dict(DATA,copper_C=20))["candidates"][1]["loop_mohm"])

    def test_stack_cannot_overlap_or_claim_an_unwritten_outer_layer(self):
        stack = copy.deepcopy(DATA)
        stack["layers"][1]["z_mm"] = .01
        with self.assertRaisesRegex(ValueError,"overlapping"):
            compare(GOAL,stack)

    def test_firmware_pin_and_exclusive_claim(self):
        design = geometry(compare(GOAL,DATA)["candidates"][1],DATA)
        pins = terminals(design)
        with self.assertRaisesRegex(ValueError,"stale"):
            contract(DATA,{**pins,"J2.3":"PWM"},"rev","hash")
        bad = copy.deepcopy(DATA)
        bad["io"][1]["resources"].append("TIMER_A")
        with self.assertRaisesRegex(ValueError,"shared"):
            contract(bad,pins,"rev","hash")

    def test_live_files_not_report(self):
        if not doctor()["editable_ready"]:
            self.skipTest("no pinned offline builder")
        design = geometry(compare(GOAL,DATA)["candidates"][1],DATA)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r = emit(root,design)
            self.assertEqual(r["raw"]["vias"],12)
            self.assertEqual(r["raw"]["pins"],r["netlists"]["sch"])
            self.assertEqual(r["raw"]["physical_copper_records"],[1,2])
            self.assertAlmostEqual(r["raw"]["physical_copper_mil"]["1"]*25.4,35,delta=0.1)
            board = root/"candidate/pcb/PCB1.epcb2"
            sheet = root/"candidate/sch/Schematic1/P1.esch2"
            source = sheet.read_text(encoding="utf8")
            attr = next(s for s in reversed(source.splitlines()) if '"type":"ATTR"' in s)
            sheet.write_text(source+"\n"+attr+"\n",encoding="utf8")
            with self.assertRaisesRegex(ValueError,"duplicate record ID"):
                inspect(root/"candidate",design)
            sheet.write_text(source,encoding="utf8")
            src = board.read_bytes()
            for old,new in [(b'"padNet":"PWM"',b'"padNet":"PGND"'),(b'"viaDiameter":28',b'"viaDiameter":21'),
                            (b'"width":126',b'"width":16'),(b'"unusedInnerLayers":[]',b'"unusedInnerLayers":[15,16]'),
                            (b'"thickness":1.379',b'"thickness":0')]:
                self.assertIn(old,src)
                board.write_bytes(src.replace(old,new))
                with self.assertRaises(ValueError):
                    inspect(root/"candidate",design)
