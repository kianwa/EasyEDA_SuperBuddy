"""Bounded, replayable tool calls. A generated project is still only a candidate."""
import os
from pathlib import Path
import tempfile

from . import PROTOCOL, VERSION
from .common import ROOT, canonical, digest, inventory, parse, publish, read, require, schema, write
from .explain import FIRST, review
from .firmware import contract, export
from .handoff import workflow
from .intent import brief, guard, reconcile
from .picture import previews
from .power import compare, geometry
from .project import FILES, bom, emit, inspect, terminals
from .runtime import BUILDER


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
        # A board type or action this release never builds is not a question the user can answer.
        return ("scope" if set(issues)&set(FIRST) else "clarify"),issues
    if result["selected"] is None:
        return "rejected",sorted(set(k for c in result["candidates"] for k in c["findings"]))
    return "candidate",list(CHECKS)


def documents(text,proposal,report,power,design,profile,eco):
    """Everything a person reads first. Regenerated on verify, so a picture cannot outlive its data."""
    return {"REVIEW_HOLD.md":review(text,proposal,report,power,eco),
            **previews(text,proposal,report,power,design,profile)}


def conclusion(text,proposal,revision,power,trace):
    state,issues = verdict(text,proposal,power)
    report = dict(status="HOLD",version=VERSION,revision=revision,state=state,
                  findings=issues,editable=False,source="DECLARED_ASSUMPTIONS_ONLY")
    if trace:
        if "proposals" in trace:
            proposals = trace["proposals"]
        else:
            records = trace.get("responses",[trace])
            proposals = [parse(row["calls"][int(bool(row.get("retried")))]["raw"]) for row in records]
        agreed,conflicts = reconcile(text,proposals)
        require(agreed==proposal and conflicts==trace.get("conflicts",[]),"proposal or model conflict changed")
        if conflicts:
            report["model_conflicts"] = conflicts
    if power:
        report.update(selected=power["selected"],options=[dict(id=c["option"],drop_mV=round(c["drop_mV"],2),
                      blockers=c["findings"]) for c in power["candidates"]])
    return report


def bind(report,checks,profile,design):
    if "raw" not in checks:
        require(checks==dict(scope="plan only",native_eda="NOT_RUN"),"invalid plan checks")
        raw = dict(pins=terminals(design),project_sha256=None)
    else:
        raw = checks["raw"]
        for layer in (profile["layers"][0],profile["layers"][-1]):
            actual = raw["physical_copper_mil"][str(layer["id"])]*25.4
            require(abs(actual-layer["copper_um"])<0.1,"outer copper differs from file; use --plan-only")
    report.update(editable="raw" in checks,project_sha256=raw["project_sha256"])
    return contract(profile,raw["pins"],report["revision"],raw["project_sha256"])


def change_order(baseline,receipt,profile,proposal,report,design,checks):
    previous = verify(baseline,receipt)
    require(previous["state"]=="candidate" and read(baseline/"profile.json")==profile,
            "ECO requires unchanged profile and candidate baseline")
    old = read(baseline/"request.json")["proposal"]
    delta = {k:[old[k],v] for k,v in proposal.items() if v!=old[k]}
    if design:
        require(delta.keys()<={"continuous_A","peak_A"},"only current changes allowed; start a new baseline")
        before = read(baseline/"design.json")
        require(all(before[k]==design[k] for k in ("board","sch","parts")) and
                before["pcb"]["place"]==design["pcb"]["place"],"protected geometry or topology changed")
        if report["editable"] and previous["editable"]:
            require(read(baseline/"checks.json")["raw"]["uid"]==checks["raw"]["uid"],"changed UID")
    return dict(prior_receipt=receipt,goals=delta,old_option=previous["selected"],
                new_option=report.get("selected"),recheck=CHECKS+["firmware_binding","DC_NETWORK"])


def verify(root,receipt,baseline=None):
    root = Path(os.path.abspath(root))
    require(root.resolve()==root,"redirected candidate")
    marker = root/"receipt.json"
    require(digest(marker.read_bytes())==receipt,"receipt digest differs from independently saved value")
    r = read(marker)
    require(r["status"]=="HOLD" and inventory(root,["receipt.json"])==r["files"],"missing, changed or unexpected file")
    seed = schema(read(root/"request.json"),"proposal input protocol request_sha256")
    proposal,profile,text = seed["proposal"],read(root/"profile.json"),seed["input"]
    revision = freeze(text,proposal,profile)
    require(seed["protocol"]==PROTOCOL and seed["request_sha256"]==brief(text)["request_sha256"],
            "request revision mismatch")
    power = None if guard(text,proposal) else compare(proposal,profile)
    allowed = {"request.json","profile.json","workflow.json"}
    trace = None
    if "model.json" in r["files"]:
        allowed.add("model.json")
        trace = read(root/"model.json")
    report = conclusion(text,proposal,revision,power,trace)
    if power:
        require(read(root/"power.json")==power,"changed electrical results")
        allowed.add("power.json")
    design = checks = None
    if report["state"]=="candidate":
        allowed.update(("design.json","checks.json"))
        design = geometry(select(power),profile)
        require(read(root/"design.json")==design,"changed design")
        checks = read(root/"checks.json")
        if "raw" in checks:
            allowed.update("candidate/"+k for k in FILES)
            raw = inspect(root/"candidate",design)
            require(raw==checks["raw"] and checks["upstream"]==BUILDER and checks["native_eda"]=="NOT_RUN"
                    and checks["offline_erc"]==[] and all(f["code"]=="D006" for f in checks["offline_drc"])
                    and checks["netlists"]=={"sch":raw["pins"],"pcb":raw["pins"]},
                    "raw project differs")
        interface = bind(report,checks,profile,design)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp).resolve()
            export(target,interface)
            bom(target/"BOM_HOLD.csv",design)
            generated = inventory(target)
            allowed.update(generated)
            require(all(r["files"].get(k)==h for k,h in generated.items()),"firmware or BOM not bound to board")
    require(canonical(r["report"])==canonical(report),"changed conclusion or project binding")
    require(read(root/"workflow.json")==workflow(report),"stale work order")
    eco = read(root/"eco.json") if (root/"eco.json").is_file() else None
    if eco:
        allowed.add("eco.json")
        require(eco["new_option"]==report.get("selected"),"stale ECO selection")
    if baseline:
        require(eco and eco==change_order(baseline,eco["prior_receipt"],profile,proposal,report,design,checks),
                "baseline or ECO differs")
    for name,body in documents(text,proposal,report,power,design,profile,eco).items():
        allowed.add(name)
        require(r["files"].get(name)==digest(body.encode()),"report or picture differs from its data: "+name)
    require(allowed==r["files"].keys(),"unexpected artifact for this state")
    return report


def run(text,proposal,dest,*,profile=None,editable=True,baseline=None,receipt=None,trace=None):
    seed = brief(text)
    data = read(profile or ROOT/"examples/bridge.json")
    revision = freeze(text,proposal,data)
    power = None if guard(text,proposal) else compare(proposal,data)
    report = conclusion(text,proposal,revision,power,trace)
    require(bool(baseline)==bool(receipt),"baseline and independent receipt required together")
    if baseline:
        require(verify(baseline,receipt)["state"]=="candidate" and read(baseline/"profile.json")==data,
                "ECO requires unchanged profile and candidate baseline")
    def build(root):
        write(root/"request.json",dict(input=text,proposal=proposal,protocol=PROTOCOL,request_sha256=seed["request_sha256"]))
        write(root/"profile.json",data)
        if trace:
            write(root/"model.json",trace)
        if power:
            write(root/"power.json",power)
        design = eco = checks = None
        if report["state"]=="candidate":
            design = geometry(select(power),data)
            write(root/"design.json",design)
            bom(root/"BOM_HOLD.csv",design)
            checks = emit(root,design) if editable else dict(scope="plan only",native_eda="NOT_RUN")
            write(root/"checks.json",checks)
            export(root,bind(report,checks,data,design))
        if baseline:
            eco = change_order(baseline,receipt,data,proposal,report,design,checks)
            write(root/"eco.json",eco)
        write(root/"workflow.json",workflow(report))
        for name,body in documents(text,proposal,report,power,design,data,eco).items():
            (root/name).parent.mkdir(exist_ok=True)
            with (root/name).open("xb") as out:
                out.write(body.encode())
        return report
    return publish(dest,build)
