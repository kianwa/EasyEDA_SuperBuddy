"""Bounded, replayable tool calls. A generated project is still only a candidate."""
from pathlib import Path
import tempfile

from . import PROTOCOL, VERSION
from .common import ROOT, canonical, digest, inventory, publish, read, require, write
from .firmware import contract, export
from .handoff import workflow
from .intent import brief, guard
from .power import compare, geometry
from .project import bom, emit, inspect, terminals


CHECKS = ["LOGICAL_STACK_NOT_PHYSICAL","REFERENCE_PLANE_NOT_FILLED","SYNTHETIC_LANDS_ONLY",
          "INDEPENDENT_PROTECTION_REQUIRED","CONFIRM_EXTERNAL_CONTROLLER","NATIVE_ERC_DRC_NOT_RUN",
          "PCB_DFM_NOT_RUN","SMT_DFM_NOT_RUN","BENCH_NOT_RUN"]


def select(result):
    return next(c for c in result["candidates"] if c["option"]==result["selected"])


def freeze(text,proposal,data):
    return digest(canonical(dict(protocol=PROTOCOL,text=text,proposal=proposal,profile=data)))


def verdict(text, proposal, result):
    issues = guard(text,proposal)
    if issues:
        return "clarify",issues
    if result["selected"] is None:
        return "rejected",sorted(set(k for c in result["candidates"] for k in c["findings"]))
    return "candidate",list(CHECKS)


def verify(root,receipt):
    root = root.resolve()
    marker = root/"receipt.json"
    require(digest(marker.read_bytes())==receipt,"receipt digest differs from independently saved value")
    r = read(marker)
    require(r["status"]=="HOLD" and inventory(root,["receipt.json"])==r["files"],"missing, changed or unexpected file")
    seed = read(root/"request.json")
    proposal,profile,text = seed["proposal"],read(root/"profile.json"),seed["input"]
    revision = freeze(text,proposal,profile)
    require(revision==r["report"]["revision"],"request revision mismatch")
    power = None if guard(text,proposal) else compare(proposal,profile)
    state,flags = verdict(text,proposal,power)
    require(r["report"]["state"]==state and r["report"]["findings"]==flags,"changed conclusion")
    require(read(root/"workflow.json")==workflow(r["report"]),"stale work order")
    if power:
        require(read(root/"power.json")==power and r["report"]["selected"]==power["selected"],"changed electrical results")
    if state=="candidate":
        design = geometry(select(power),profile)
        require(read(root/"design.json")==design,"changed design")
        checks = read(root/"checks.json")
        if r["report"]["editable"]:
            raw = inspect(root/"candidate",design)
            require(raw==checks["raw"] and all(checks["netlists"][k]==raw["pins"] for k in ("sch","pcb")),
                    "raw project differs")
        else:
            raw = dict(pins=terminals(design),project_sha256=None)
        interface = contract(profile,raw["pins"],revision,raw["project_sha256"])
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp).resolve()
            export(target,interface)
            bom(target/"BOM_HOLD.csv",design)
            require(all(r["files"].get(k)==h for k,h in inventory(target).items()),"firmware or BOM not bound to board")
    else:
        require(not any((root/k).exists() for k in ("design.json","candidate","firmware","BOM_HOLD.csv")),
                "blocked request contains artifacts")
    return r["report"]


def run(text,proposal,dest,*,profile=None,editable=True,baseline=None,receipt=None,trace=None):
    seed = brief(text)
    data = read(profile or ROOT/"examples/bridge.json")
    revision = freeze(text,proposal,data)
    power = None if guard(text,proposal) else compare(proposal,data)
    state,issues = verdict(text,proposal,power)
    previous = None
    require(bool(baseline)==bool(receipt),"baseline and independent receipt required together")
    if baseline:
        previous = verify(baseline,receipt)
        require(previous["state"]=="candidate" and read(baseline/"profile.json")==data,
                "ECO requires unchanged profile and candidate baseline")
    def build(root):
        write(root/"request.json",dict(input=text,proposal=proposal,protocol=PROTOCOL,request_sha256=seed["request_sha256"]))
        write(root/"profile.json",data)
        if trace:
            write(root/"model.json",trace)
        report = dict(status="HOLD",version=VERSION,revision=revision,state=state,
                      findings=issues,editable=False,source="DECLARED_ASSUMPTIONS_ONLY")
        if trace and trace.get("conflicts"):
            report["model_conflicts"] = trace["conflicts"]
        if power:
            write(root/"power.json",power)
            report.update(selected=power["selected"],options=[dict(id=c["option"],drop_mV=round(c["drop_mV"],2),
                          blockers=c["findings"]) for c in power["candidates"]])
        if state=="candidate":
            design = geometry(select(power),data)
            write(root/"design.json",design)
            bom(root/"BOM_HOLD.csv",design)
            checks = emit(root,design) if editable else dict(scope="plan only",native_eda="NOT_RUN")
            write(root/"checks.json",checks)
            raw = checks.get("raw",dict(pins=terminals(design),project_sha256=None))
            report.update(editable=editable,project_sha256=raw["project_sha256"])
            export(root,contract(data,raw["pins"],revision,raw["project_sha256"]))
            with (root/"REVIEW_HOLD.md").open("x",encoding="utf8",newline="\n") as f:
                f.write("# HOLD / 工程复核，不可送厂\n\n" + ("未生成实际工程，仅声明。\n" if not editable else
                        "已核离线端子与直线/孔记录。上游 D006：没有参考地铺铜；1/15/16/2 是逻辑层，不是物理叠层。\n") +
                        "1. 核真实线束、端子、孔铜、电源与独立关断。确认人工位置、参考面、供回铜及机械间隙。\n"
                        "2. 原生图面、逐脚、重铺、保存重载、ERC 和 DRC 分项回读。变更后重算并冻结新版。\n"
                        "3. 核同版 Gerber、钻孔、阻焊、钢网、BOM 与坐标。嘉立创 PCB 与 SMT DFM 分开留证。\n"
                        "4. 由合格人员评审保护和限能台架，先做无源检查与首件测量；不得自动驱动负载。\n")
        if previous:
            old = read(baseline/"request.json")["proposal"]
            delta = {k:[old[k],v] for k,v in proposal.items() if v!=old[k]}
            if state=="candidate":
                before = read(baseline/"design.json")
                require(all(before[k]==design[k] for k in ("board","sch","parts")) and
                        before["pcb"]["place"]==design["pcb"]["place"],"protected geometry or topology changed")
                if editable and previous["editable"]:
                    require(read(baseline/"checks.json")["raw"]["uid"]==raw["uid"],"changed UID")
            write(root/"eco.json",dict(prior_receipt=receipt,goals=delta,old_option=previous["selected"],
                  new_option=report.get("selected"),recheck=CHECKS+["firmware_binding","DC_NETWORK"]))
            require(verify(baseline,receipt)==previous,"baseline changed during ECO")
        write(root/"workflow.json",workflow(report))
        return report
    return publish(dest,build)
