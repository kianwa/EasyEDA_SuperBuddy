from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from superbuddy import dc, delivery, intake
from superbuddy.common import ROOT, canonical, read, write


class PowerTests(unittest.TestCase):
    def test_frozen_drop_budget_has_no_margin_on_any_supported_python(self):
        data = read(ROOT/"examples/distribution.json")
        # The archived four-via case previously rounded below this budget on Python 3.11.
        data["max_drop_mV"] = 104.0729445370317
        result = dc.screen(data)
        self.assertEqual(result["one_open_per_bank"]["drop_mV"],data["max_drop_mV"])
        self.assertIn("LOOP_DROP_LIMIT",result["findings"])

    def test_return_fails_despite_drop_and_changes_priority(self):
        data = read(ROOT/"examples/distribution.json")
        result = dc.screen(data)
        self.assertLess(result["one_open_per_bank"]["drop_mV"],data["max_drop_mV"])
        self.assertAlmostEqual(result["rails"]["GND"][1]["max_via_peak_A"],13/3)
        self.assertIn("GND/return: VIA_PEAK_LIMIT",result["findings"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"board"
            report = intake.run("检查主板",path,dc=data)
            self.assertEqual(report["review_first"][0],"A04")
            self.assertEqual(intake.verify(path,report["receipt_sha256"])["dc_findings"],result["findings"])
        data["return"]["series"][1]["count"] = 6
        six = dc.screen(data)
        self.assertLess(six["one_open_per_bank"]["drop_mV"],result["one_open_per_bank"]["drop_mV"])
        self.assertEqual((six["findings"],six["status"]),([],"HOLD"))

    def test_no_silent_open_path_or_duplicate_layer(self):
        data = read(ROOT/"examples/distribution.json")
        data["return"]["series"][1]["count"] = 1
        result = dc.screen(data)
        self.assertIsNone(result["one_open_per_bank"])
        self.assertIn("GND/return: OPEN_CIRCUIT",result["findings"])
        data["return"]["series"][0]["parallel"][1]["layer"] = "L2"
        with self.assertRaises(ValueError):
            dc.screen(data)

    def test_overload_does_not_mask_reversed_contact_ratings(self):
        data = read(ROOT/"examples/distribution.json")
        data["supply"]["series"][0].update(limit_A=5,limit_peak_A=4)
        with self.assertRaises(ValueError):
            dc.screen(data)


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.files = {k:root/k for k in ("sch","pcb","bom","pnp","gerber","pins","board")}
        props = {"Unique ID":"c1","Device":"D","Footprint":"F","Designator":"C1","Supplier Part":"C123",
                 "Manufacturer Part":"cap","FootprintName":"C0402","Add into BOM":"yes","Convert to PCB":"yes"}
        body = dict(version="2.0.0",projectId="project",components={"c1":dict(props=props,
                    pinInfoMap={"1":dict(number="1",net="3V3"),"2":dict(number="2",net="")})})
        write(self.files["pcb"],body)
        props["Symbol"] = "S"
        write(self.files["sch"],body)
        write(self.files["pins"],{"C1.1":"3V3","C1.2":""})
        write(self.files["board"],{"C1":dict(x=100,y=-200,rot=0,layer=1,
              pads=[["1",0,0,[],"3V3"],["1",0,0,[],"3V3"],["2",0,0,[],""]])})
        self.files["bom"].write_text("Designator\tQuantity\tFootprint\tSupplier Part\tManufacturer Part\tValue\n"
                                      "C1\t1\tC0402\tC123\tcap\t\n",encoding="utf-16")
        self.files["pnp"].write_text("Designator,Device,Footprint,Ref X,Ref Y,Mid X,Mid Y,Rotation,Layer,Pins,Value\n"
                                    "C1,cap,C0402,2.54mm,-5.08mm,2.54mm,-5.08mm,0,T,3,\n",encoding="utf-8")
        with ZipFile(self.files["gerber"],"x") as z:
            for layer in ("GTL","GBL","G1","G2","GKO","DRL"):
                z.writestr("test."+layer,b"structure only")

    def test_missing_intent_or_readback_never_proves_nc_or_placement(self):
        result = delivery.audit(**self.files,layers=4)
        self.assertEqual((result["logical_pins"],result["physical_pads"],result["status"]),(2,3,"HOLD"))
        self.assertEqual(result["gerber"]["reverse_geometry"],"NOT_RUN")
        files = dict(self.files,pins=None,board=None)
        self.assertIn("UNCLASSIFIED_EMPTY_PINS",delivery.audit(**files,layers=4)["findings"])
        with self.assertRaisesRegex(ValueError,"copper count"):
            delivery.audit(**files,layers=2)

    def test_same_network_names_are_not_pin_equivalence(self):
        pcb = read(self.files["pcb"])
        pins = pcb["components"]["c1"]["pinInfoMap"]
        pins["1"]["net"],pins["2"]["net"] = "","3V3"
        self.files["pcb"].write_bytes(canonical(pcb))
        with self.assertRaisesRegex(ValueError,"pin/net mismatch"):
            delivery.audit(**self.files,layers=4)

    def test_extra_placement_identifiers_must_not_contradict_the_bom(self):
        header,row = self.files["pnp"].read_text(encoding="utf8").splitlines()
        for column,value in (("Supplier Part","C999"),("Manufacturer Part","wrong-mpn")):
            with self.subTest(column=column):
                self.files["pnp"].write_text(f"{header},{column}\n{row},{value}\n",encoding="utf8")
                with self.assertRaisesRegex(ValueError,"placement.*C1"):
                    delivery.audit(**self.files,layers=4)
        self.files["pnp"].write_text(f"{header},Supplier Part,Manufacturer Part\n{row},C123,cap\n",encoding="utf8")
        self.assertEqual(delivery.audit(**self.files,layers=4)["placements"],1)

    def test_supplier_suffix_needs_both_netlists_and_exact_bom_identifiers(self):
        header,row = self.files["pnp"].read_text(encoding="utf8").splitlines()
        for name,sch,pcb in (("cap_C123",None,None),("cap_C123","cap_C123",None),
                             ("cap_C123","cap_C123","cap_C321"),("cap_C321","cap_C321","cap_C321"),
                             ("other_C123","other_C123","other_C123"),("cap_C123","cap_C123","cap_C123")):
            with self.subTest(name=name,sch=sch,pcb=pcb):
                for role,device in (("sch",sch),("pcb",pcb)):
                    part = read(self.files[role])
                    if device:
                        part["components"]["c1"]["props"]["DeviceName"] = device
                    self.files[role].write_bytes(canonical(part))
                placed = row.replace(",cap,",","+name+",")
                self.files["pnp"].write_text(f"{header},SMD\n{placed},No\n",encoding="utf8")
                if name==sch==pcb=="cap_C123":
                    result = delivery.audit(**self.files,layers=4)
                    self.assertEqual(result["supplier_qualified_devices"],["C1"])
                    self.assertEqual(result["smd_flag_review"],["C1"])
                else:
                    with self.assertRaisesRegex(ValueError,"(component|placement).*C1"):
                        delivery.audit(**self.files,layers=4)

    def test_physical_duplicates_and_transforms_are_checked(self):
        original = read(self.files["board"])
        moved = dict(original,C1=dict(original["C1"],x=101))
        self.files["board"].write_bytes(canonical(moved))
        with self.assertRaisesRegex(ValueError,"coordinate"):
            delivery.audit(**self.files,layers=4)
        original["C1"]["pads"][1][4] = "GND"
        self.files["board"].write_bytes(canonical(original))
        with self.assertRaisesRegex(ValueError,"duplicate pad"):
            delivery.audit(**self.files,layers=4)

    def test_matching_anchor_does_not_prove_pickup_centre(self):
        original = self.files["pnp"].read_text(encoding="utf8")
        for mid,expected in (("2.540",[]),("3.54",["PICKUP_CENTER_REVIEW:C1"])):
            with self.subTest(mid=mid):
                altered = original.replace("-5.08mm,2.54mm,",f"-5.08mm,{mid}mm,")
                self.files["pnp"].write_text(altered,encoding="utf8")
                self.assertEqual(delivery.audit(**self.files,layers=4)["findings"],expected)
