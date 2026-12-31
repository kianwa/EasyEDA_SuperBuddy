from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from superbuddy import intake, layout, tidy
from superbuddy.common import ROOT, canonical, digest, read


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.source = read(ROOT/"examples/layout.json")

    def test_intake_routes_placement_and_copper_requests(self):
        for text in ("元器件摆放更整齐","请美化这块板的走线和丝印","Tidy up component placement"):
            self.assertIn("A03",intake.brief(text)["suggested_tasks"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"review"
            r = intake.run("调整摆件",path)
            self.assertIn("layout",r["missing"])
            self.assertIn("inspect-layout",(path/"REVIEW_HOLD.md").read_text(encoding="utf8"))
            self.assertEqual(r["write_authority"],"none")

    def test_compares_three_strategies_without_sacrificing_any_net(self):
        original = deepcopy(self.source)
        r,metrics,proposal = tidy.optimize(self.source)
        self.assertEqual(original,self.source)
        self.assertEqual(r["selected"],"aligned")
        self.assertEqual((r["after"]["alignment_mm"],r["after"]["pitch_error_mm"]),(0,0))
        self.assertLess(r["after"]["length_mm"],r["trials"]["routes"]["metrics"]["length_mm"])
        self.assertLess(r["after"]["bends"],r["before"]["bends"])
        self.assertEqual(proposal["routes"]["REF"],original["routes"]["REF"])
        for ref,p in original["parts"].items():
            change = proposal["parts"][ref]
            self.assertEqual(p,dict(change,at=p["at"]) if ref in original["movable"] else change)
        for k,row in original["routes"].items():
            self.assertEqual(row,dict(proposal["routes"][k],points=row["points"]))
            self.assertLessEqual(metrics["after"]["nets"][k]["length_mm"],metrics["before"]["nets"][k]["length_mm"])
        self.assertEqual(tidy.optimize(proposal)[0]["state"],"unchanged")
        self.assertEqual((r["status"],r["native_drc"],r["write_authority"]),("HOLD","NOT_RUN","none"))

    def test_keepouts_reject_new_component_or_new_copper_only(self):
        for rect,reason in [([19.3,5.1,19.5,5.5],"courtyard"),([16,4,16.4,4.4],"obstacle")]:
            with self.subTest(rect=rect):
                report,_,new = tidy.optimize(dict(self.source,keepouts=[rect]))
                self.assertEqual(report["selected"],"routes")
                self.assertIn(reason,report["trials"]["aligned"]["blocked"])
                self.assertEqual(new["parts"],self.source["parts"])

    def test_rejects_alignment_that_lengthens_one_net(self):
        self.source["groups"][0]["start_mm"][0] = 14
        report,_,new = tidy.optimize(self.source)
        self.assertIn("would regress",report["trials"]["aligned"]["blocked"])
        self.assertEqual(new["parts"],self.source["parts"])

    def test_no_implicit_permission_or_wrong_pad(self):
        s = self.source
        locked = dict(s,movable=[],reroute=[])
        self.assertEqual(tidy.optimize(locked)[2],locked)
        for change in [dict(reroute=s["reroute"]+["REF"]),dict(reroute=["IN1"]),
                       dict(movable=["J1"]),dict(clearance_mm=0),dict(layer=True)]:
            with self.assertRaises(ValueError):
                tidy.optimize(dict(s,**change))
        s["routes"]["IN1"]["points"][-1][0] = 18.601
        with self.assertRaisesRegex(ValueError,"pad endpoint"):
            tidy.optimize(s)

    def test_check_crossings_tangencies_and_interior_pads(self):
        spec = dict(self.source,parts={
            k:dict(at=p,size=[1.6,1.6],angle=0,pads={"1":[0,0,1]})
            for k,p in zip("ABCD",[[3,8],[21,8],[12,3],[12,13]])},
            groups=[],movable=[],reroute=[],keepouts=[],routes={
                "X":dict(ends=["A.1","B.1"],kind="protected",width_mm=.4,points=[[3,8],[21,8]]),
                "Y":dict(ends=["C.1","D.1"],kind="signal",width_mm=.4,points=[[12,3],[12,13]])})
        with self.assertRaisesRegex(ValueError,"copper clearance"):
            tidy.optimize(spec)
        spec["routes"].pop("Y")
        for key in ("C","D"):
            del spec["parts"][key]
        # A keepout just touching trace radius plus clearance is not a positive margin.
        with self.assertRaisesRegex(ValueError,"obstacle"):
            tidy.optimize(dict(spec,keepouts=[[10,8.45,11,9]]))
        self.assertEqual(tidy.optimize(dict(spec,keepouts=[[10,8.451,11,9]]))[0]["state"],"unchanged")

    def test_direct_path_is_not_allowed_to_cut_across_another_pad(self):
        s = self.source
        s["parts"]["J1"]["pads"]["1"][0] = -1
        s["parts"]["J1"]["pads"]["2"] = [1,-7.5,1.2]
        s["routes"]["IN1"]["points"][0] = [2.5,4]
        s["routes"]["IN2"]["points"][0] = [4.5,4]
        with self.assertRaisesRegex(ValueError,"pad clearance: IN1 / J1.2"):
            tidy.optimize(s)

    def test_replay_is_order_independent_and_rechecks_even_with_updated_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"case"
            info = tidy.run(self.source,folder)
            self.assertEqual(tidy.verify(folder,info["receipt_sha256"])["selected"],"aligned")
            with self.assertRaises(ValueError):
                tidy.run(self.source,folder)
            for member in ("proposal.json","comparison.svg","metrics.json","REVIEW_HOLD.md"):
                file = folder/member
                raw = file.read_bytes()
                file.write_bytes(raw+b" ")
                receipt = read(folder/"receipt.json")
                receipt["files"][member] = digest(file.read_bytes())
                (folder/"receipt.json").write_bytes(canonical(receipt))
                with self.assertRaisesRegex(ValueError,"layout replay"):
                    tidy.verify(folder,digest(canonical(receipt)))
                file.write_bytes(raw)
                receipt["files"][member] = digest(raw)
                (folder/"receipt.json").write_bytes(canonical(receipt))


class SavedBoardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.board = Path(temp.name)/"board.epcb2"
        self.records = [("DOCHEAD",dict(docType="FOOTPRINT")),("LINE",{}),
                        ("DOCHEAD",dict(docType="PCB")),("LAYER",dict(layerId=1,use=True,layerType="TOP"))]
        for ref,x in (("D1",0),("D2",100)):
            self.records.extend([("COMPONENT",dict(layerId=1,x=x,y=0,angle=0)),
                                 ("ATTR",dict(key="Designator",parentId=str(len(self.records)),
                                              valueVisible=True,value=ref,angle=0))])
        self.header = self.records.copy()
        self.records.extend([("LINE",dict(netName="S",layerId=1,startX=0,startY=0,endX=100,endY=0,width=6)),
                             ("LINE",dict(netName="S",layerId=1,startX=100,startY=0,endX=100,endY=2,width=6)),
                             ("LINE",None),("VIA",dict(netName="GND",centerX=100,centerY=0))])

    def inspect(self):
        self.board.write_bytes(b"\n".join(canonical(dict(id=str(i),type=k))+b"||"+
                               (canonical(body) if body is not None else b"")+b"|"
                               for i,(k,body) in enumerate(self.records)))
        return layout.inspect(self.board,[dict(axis="x",refs=["D1","D2"],start_mm=[0,0],pitch_mm=2.54)],.1)

    def test_footprint_lines_not_counted_and_mil_converted(self):
        r = self.inspect()
        self.assertEqual((r["lines"],r["length_mm"],r["short_segments"],r["vias"]),(2,2.5908,1,1))
        self.assertEqual(r["arrays"][0]["pitch_error_mm"],0)
        self.assertEqual(r["coverage"]["empty_records"]["LINE"],1)
        self.assertEqual(r["first_64_per_kind"]["right_or_tighter"][0]["x_mm"],2.54)
        self.assertEqual(r["native_drc"],"NOT_RUN")
        self.records[-1][1]["netName"] = "S"
        self.assertEqual(self.inspect()["two_line_bends"],0)

    def test_ambiguous_board_and_missing_readback_fail_closed(self):
        self.records.append(("DOCHEAD",dict(docType="PCB")))
        with self.assertRaisesRegex(ValueError,"one PCB"):
            self.inspect()
        self.records.pop()
        self.records[3][1]["use"] = False
        with self.assertRaisesRegex(ValueError,"active routing layers"):
            self.inspect()

    def test_two_line_turns_by_change_of_travel_direction(self):
        # Vectors from the joint to the two free ends, in mil.
        cases = [
            ((-6,0),(9,0),"straight",0),
            ((3,3),(-8,-8),"straight",0),
            ((-10,0),(5,5),"turn_45",0),
            ((6,0),(-4,-4),"turn_45",0),
            ((-10,0),(-4,0),"foldback",1),
            ((3,3),(8,8),"foldback",1),
            ((-10,0),(0,2),"other",1),      # 90 degrees
            ((-10,0),(-2,2),"other",1),     # 135 degrees
            ((-10,0),(-2,.001),"other",1),  # almost, but not quite, a foldback
            ((-10,0),(3,2),"other",0),
        ]
        for a,b,kind,tight in cases:
            with self.subTest(a=a,b=b):
                self.records = self.header + [
                    ("LINE",dict(netName="S",layerId=1,startX=100,startY=-50,
                                 endX=100+x,endY=-50+y,width=6)) for x,y in (a,b)]
                r = self.inspect()
                self.assertEqual(r["two_line_turns"],{k:int(k==kind) for k in
                                 ("straight","turn_45","foldback","other")})
                self.assertEqual(r["two_line_bends"],int(kind!="straight"))
                self.assertEqual(r["right_or_tighter"],tight)
                foldback = kind=="foldback"
                self.assertEqual(r["review_nets"]["foldback"],{"S":1} if foldback else {})
                spot = dict(net="S",layer=1,x_mm=2.54,y_mm=-1.27)
                self.assertEqual(r["first_64_per_kind"]["foldback"],[spot] if foldback else [])
                self.assertEqual((r["status"],r["native_drc"],r["write_authority"]),("HOLD","NOT_RUN","none"))

    def test_turn_classification_is_independent_of_segment_lengths(self):
        for scale in (.0001,1,100000):
            with self.subTest(scale=scale):
                self.records = self.header + [
                    ("LINE",dict(netName="S",layerId=1,startX=-scale,startY=0,endX=0,endY=0,width=6)),
                    ("LINE",dict(netName="S",layerId=1,startX=0,startY=0,endX=scale,endY=scale,width=6))]
                r = self.inspect()
                self.assertEqual((r["two_line_bends"],r["right_or_tighter"]),(1,0))
                self.assertEqual(r["two_line_turns"]["turn_45"],1)

    def test_foldback_requires_exactly_two_ends_without_matching_via(self):
        lines = [("LINE",dict(netName="S",layerId=1,startX=x,startY=0,endX=0,endY=0,width=6))
                 for x in (10,20,30)]
        cases = {
            "branch":lines,
            "via":lines[:2]+[("VIA",dict(netName="S",centerX=0,centerY=0))],
            "different net":[lines[0],("LINE",dict(lines[1][1],netName="T"))],
            "different layer":[("LAYER",dict(layerId=2,use=True,layerType="BOTTOM")),
                               lines[0],("LINE",dict(lines[1][1],layerId=2))],
        }
        for name,records in cases.items():
            with self.subTest(case=name):
                self.records = self.header + records
                r = self.inspect()
                self.assertEqual(sum(r["two_line_turns"].values()),0)
                self.assertFalse(r["first_64_per_kind"]["foldback"])

    def test_foldback_locations_are_bounded_without_truncating_counts(self):
        self.records = self.header + [
            ("LINE",dict(netName="S",layerId=1,startX=x,startY=y,endX=0,endY=y,width=6))
            for y in range(65) for x in (10,20)]
        r = self.inspect()
        self.assertEqual(r["two_line_turns"]["foldback"],65)
        self.assertEqual(r["review_nets"]["foldback"],{"S":65})
        self.assertEqual(len(r["first_64_per_kind"]["foldback"]),64)
