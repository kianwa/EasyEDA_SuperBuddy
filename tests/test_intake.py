import tempfile
import unittest
from pathlib import Path

from buddy import execute, parser
from superbuddy import intake, routing
from superbuddy.common import ROOT, read


class IntakeTests(unittest.TestCase):
    def test_default_cli_never_selects_a_demo_topology(self):
        with tempfile.TemporaryDirectory() as tmp:
            for i,(text,codes) in enumerate([
                ("我想做个蓝牙花盆",{"A01"}),
                ("六层 24 V 配电板，复核电流、钻孔和 PCB 布局。",{"A03","A04","T01","T07"}),
                ("Please check DDR memory timing.",{"T02"}),
                ("首板采集数据乱码，检查串口固件",{"A07","A13"}),
                ("四层四线风扇转接板，12 V、4 A",{"T01","A04"}),
            ]):
                folder = Path(tmp)/str(i)
                result = execute(parser().parse_args(["run",text,"--out",str(folder)]))
                self.assertTrue(codes<=set(result["tasks"]))
                self.assertFalse(result["editable"] or (folder/"candidate").exists())
                self.assertEqual(read(folder/"project.json")["text"],text)
                self.assertEqual(result["write_authority"],"none")
                self.assertNotIn("风扇",result["next"])
                self.assertNotIn("peak_A",str(intake.brief(text)))
                self.assertTrue(all(r["execution"]=="NOT_RUN" for r in read(folder/"workflow.json")["tasks"]))

    def test_host_cannot_invent_evidence_or_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"work"
            proposal = dict(tasks=["A04"],quotes={"power":"5V"})
            for invalid in (proposal,dict(proposal,write=True),dict(tasks=["T11"],quotes={})):
                with self.assertRaises(ValueError):
                    intake.run("检查 USB 接口",folder,proposals=[invalid])
            self.assertFalse(folder.exists())
            report = intake.run("输入 5V，输出 3V3",folder,proposals=[proposal,dict(proposal,quotes={"power":"3V3"})])
            self.assertEqual(report["conflicts"],["power"])
            self.assertNotIn("power",report["quote_candidates"])
            self.assertEqual(report["missing"][0],"power")

    def test_revision_retains_review_not_old_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"a",Path(tmp)/"b"
            base = intake.run("核对 5V 供电",a,project="alpha",proposals=[dict(tasks=[],quotes={"power":"5V"})])
            with self.assertRaises(ValueError):
                intake.run("换接口",b,project="beta",baseline=a,receipt=base["receipt_sha256"])
            new = intake.run("换接口",b,project="alpha",baseline=a,receipt=base["receipt_sha256"])
            self.assertEqual(new["tasks"],["A02","A04"])
            self.assertIn("power",new["missing"])
            self.assertEqual(intake.verify(b,new["receipt_sha256"],a)["baseline_check"],"PASS")
            (a/"workflow.json").write_text("{}")
            with self.assertRaises(ValueError):
                intake.verify(b,new["receipt_sha256"],a)

    def test_export_only_does_not_start_a_new_design(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = intake.run("核对两份网表、BOM 和 Gerber",Path(tmp)/"audit")
            self.assertEqual(result["missing"],["exports"])
            self.assertFalse(result["editable"])

    def test_new_project_preserves_operating_and_build_constraints(self):
        text = "想做一台户外记录仪，最低 -20 C，只能单面贴装，有旧版手册。"
        provided = {"environment":"最低 -20 C","process":"只能单面贴装","evidence":"有旧版手册"}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"outdoor"
            report = intake.run(text,folder,proposals=[dict(tasks=["A01"],quotes=provided)])
            self.assertEqual(report["quote_candidates"],provided)
            self.assertTrue({"power","loads","protection","firmware"}<=set(report["missing"]))
            self.assertTrue(set(report["missing"]).isdisjoint(provided))
            self.assertEqual(report["state"],"clarify")

    def test_calibration_is_bound_to_model_runtime_and_prompts(self):
        record = read(ROOT/"evidence/routing.json")
        model = record["models"][0]
        identity = model["identity"]
        selected = routing.policy(identity,record)
        self.assertTrue(set(selected["missed"])<=set(routing.score(record)[0]["missed"]["base"]))
        self.assertEqual(routing.policy(dict(identity,threads=1+identity["threads"]),record)["evidence"],"NOT_RUN")
        model["calls"]["base"][0]["prompt_sha256"] = "stale"
        with self.assertRaisesRegex(ValueError,"prompt"):
            routing.policy(identity,record)
