"""Score unmodified model outputs separately from the deterministic tool and the hold state."""
import re
import subprocess

from . import PROTOCOL, VERSION
from .common import ROOT, canonical, digest, parse, read, require, schema, unique, write
from .flow import run, verify
from .intent import FIELDS, guard, reconcile
from .models import INVESTIGATE, RETRY, SYSTEM, TRAIN, focus, investigate, prompt_bytes
from .power import compare


def cases():
    return read(ROOT/"examples/cases.json")


def suite_id():
    files = [ROOT/"examples/cases.json",ROOT/"examples/bridge.json",ROOT/"buddy.py",*sorted((ROOT/"superbuddy").glob("*.py"))]
    return digest(canonical({p.name:digest(p.read_bytes().replace(b"\r\n",b"\n")) for p in files}))


def fixture(case):
    return dict(tool=case.get("tool","compare"),**dict(zip(FIELDS,case["values"],strict=True)))


def training(records):
    require(type(records) is list and 0<len(records)<=100,"reviewed records required")
    seen = {tuple(c["values"]) for c in cases()}
    for line in TRAIN.splitlines():
        if line.startswith("{"):
            example = parse(line)
            seen.add(tuple(example[k] for k in FIELDS))
    sources = set()
    for row in records:
        schema(row,"source license review text accept reject reason")
        require(row["review"]=="approved" and row["license"]=="CC0-1.0" and
                re.fullmatch(r"synthetic-[a-z0-9-]{1,50}",row["source"]) and row["source"] not in sources,
                "needs unique, approved synthetic source")
        sources.add(row["source"])
        require(isinstance(row["reason"],str) and 1<=len(row["reason"])<=180 and
                re.fullmatch(r"[\w .,:，。；、-]{1,150}",row["text"]),"unreviewable text")
        a,b = row["accept"],row["reject"]
        require(not guard(row["text"],a) and any(x.startswith("MODEL_MISMATCH_") for x in guard(row["text"],b)),
                "unproven preference")
        compare(a,read(ROOT/"examples/bridge.json"))
        signature = tuple(a[k] for k in FIELDS)
        require(signature not in seen,"test overlap or duplicate")
        seen.add(signature)
    return records


def augmentation(path):
    if not path:
        return ""
    record = training(read(path))[0]
    return f'Example: {record["text"]}\n{canonical(record["accept"]).decode()}\n'


def curate(path,dest):
    rows = training(read(path))
    with dest.open("xb") as out:
        for row in rows:
            out.write(canonical(dict(prompt=row["text"],chosen=row["accept"],rejected=row["reject"],
                      source=row["source"],reason=row["reason"],license=row["license"]))+b"\n")
    return dict(rows=len(rows),sha256=digest(dest.read_bytes()),trained=False)


def grade(case,proposal,trace,report,extra):
    calls = trace["calls"]
    expected = fixture(case)
    require(calls,"missing model trace")
    raw = [parse(row["raw"]) for row in calls]
    issues = guard(case["text"],raw[0])
    retry = issues if issues and all(i.startswith("MODEL_MISMATCH_") for i in issues) else []
    require(trace.get("retried",[])==retry,"unjustified or missing retry")
    prompts = [(SYSTEM,extra+TRAIN+case["text"])]
    if retry:
        prompts.append((RETRY,case["text"]))
    require(len(raw)>=len(prompts) and raw[len(prompts)-1]==proposal,"proposal not bound to response")
    problem = None if guard(case["text"],proposal) else focus(compare(proposal,read(ROOT/"examples/bridge.json")))
    if problem:
        prompts.append((INVESTIGATE,"Investigate: "+problem))
    require(trace.get("target")==problem and
            [row["prompt_sha256"] for row in calls]==[digest(prompt_bytes(*p)) for p in prompts],
            "prompt or investigation changed")
    first = raw[0]==expected
    tools = [x["inspect"] for x in raw if "inspect" in x]
    action_ok = tools==([case["inspect"]] if case["inspect"] else [])
    facts_ok = proposal==expected
    if tools:
        reference = investigate(compare(proposal,read(ROOT/"examples/bridge.json")),tools[-1])
        action_ok = action_ok and trace.get("investigation")==reference
    flow_ok = report["state"]==case["state"] and report.get("selected")==case["selected"]
    return dict(first_proposal=first,final_proposal=facts_ok,investigation=action_ok,workflow=flow_ok,
                status="PASS" if facts_ok and action_ok and flow_ok else "HOLD")


def exercise(model,root,editable):
    data = read(ROOT/"examples/bridge.json")
    root.mkdir()
    rows = {}
    base = None
    for case in cases():
        key = case["id"]
        dest = root/key
        phase,trace,proposal = "inference",None,None
        try:
            proposal,trace = model.propose(case["text"],data)
            phase = "baseline"
            require(key!="eco" or base is not None,"no candidate baseline")
            opts = dict(baseline=root/"normal",receipt=base) if key=="eco" else {}
            phase = "candidate"
            report = run(case["text"],proposal,dest,editable=editable,trace=trace,**opts)
            phase = "verification"
            receipt = report.pop("receipt_sha256")
            require(verify(dest,receipt,opts.get("baseline"))==report,"receipt mismatch")
            if key=="normal" and report["state"]=="candidate":
                base = receipt
            phase = "grading"
            result = grade(case,proposal,trace,report,model.extra)
            semantic = {f:digest(canonical(read(dest/f))) for f in ("design.json","power.json") if (dest/f).exists()}
            if report["editable"]:
                raw = read(dest/"checks.json")["raw"]
                semantic["pins"] = digest(canonical(raw["pins"]))
            rows[key] = dict(**result,trace=trace,proposal=proposal,receipt_sha256=receipt,
                             state=report["state"],selected=report.get("selected"),editable=report["editable"],
                             project_sha256=report.get("project_sha256"),semantic=semantic)
        except (ValueError,OSError,KeyError,TypeError,IndexError,subprocess.SubprocessError) as exc:
            rows[key] = dict(status="HOLD",error=type(exc).__name__,phase=phase,trace=trace)
            if trace:
                rows[key]["first_proposal"] = parse(trace["calls"][0]["raw"])==fixture(case)
    return dict(identity=model.identity,rows=rows,passed=sum(x["status"]=="PASS" for x in rows.values()),
                first=sum(bool(x.get("first_proposal")) for x in rows.values()))


def differences(results):
    conflicts = {}
    for c in cases():
        key = c["id"]
        rows = [m["rows"][key] for m in results]
        if all("proposal" in r for r in rows):
            _,fields = reconcile(c["text"],[r["proposal"] for r in rows])
            if any(r["semantic"]!=rows[0]["semantic"] for r in rows[1:]):
                fields.append("ENGINEERING_ARTIFACTS")
            if fields:
                conflicts[key] = fields
        else:
            conflicts[key] = ["INCOMPLETE"]
    return conflicts


def evaluate(models,root,editable):
    require(len(models)>=2 and len({m.identity["gguf_sha256"] for m in models})==len(models),
            "matrix requires at least two distinct GGUFs")
    require(all(m.extra==models[0].extra and all(m.identity[k]==models[0].identity[k]
                for k in ("runner_sha256","context","threads")) for m in models),"unequal context or runtime")
    root.mkdir()
    results = [exercise(m,root/f"model-{i+1}",editable) for i,m in enumerate(models)]
    conflicts = differences(results)
    suite = dict(version=VERSION,protocol=PROTOCOL,suite_sha256=suite_id(),models=results,
                 additional_context_sha256=digest(models[0].extra.encode()),conflicts=conflicts,
                 scope="local inference and offline files" if editable else "local inference and declarations",
                 product_release="HOLD")
    write(root/"matrix.json",suite)
    return dict(tests=[dict(model=m["identity"]["model"],first=m["first"],passed=m["passed"],
                 total=len(cases())) for m in results],conflicts=conflicts,status="HOLD",
                 matrix_sha256=digest((root/"matrix.json").read_bytes()))


def replay(matrix,reviewed=None):
    doc = read(matrix)
    require(doc["suite_sha256"]==suite_id() and doc["version"]==VERSION and doc["protocol"]==PROTOCOL,
            "version or evaluation set changed")
    models = unique((m["identity"]["gguf_sha256"],m) for m in doc["models"])
    require(len(models)>=2,"at least two models required")
    extra = ""
    if reviewed or doc["additional_context_sha256"]!=digest(b""):
        extra = augmentation(reviewed or ROOT/"examples/reviewed.json")
    require(doc["additional_context_sha256"]==digest(extra.encode()),"reviewed context differs")
    require(differences(doc["models"])==doc["conflicts"],"conflicts changed")
    reports = []
    for m in models.values():
        require(all(m["identity"][k]==doc["models"][0]["identity"][k]
                    for k in ("runner_sha256","context","threads")),"unequal runtime")
        require(set(m["rows"])=={c["id"] for c in cases()},"missing test case")
        for case in cases():
            row = m["rows"][case["id"]]
            if "error" in row:
                require(row["status"]=="HOLD","missing run cannot pass")
                calls = (row.get("trace") or {}).get("calls",[])
                require(bool(row.get("first_proposal"))==bool(calls and parse(calls[0]["raw"])==fixture(case)),
                        "error row first score mismatch")
                continue
            grade_now = grade(case,row["proposal"],row["trace"],row,extra)
            require(all(row[k]==v for k,v in grade_now.items()),"score mismatch")
            require(all(row["trace"][k]==v for k,v in m["identity"].items()),"model mismatch")
        require(m["passed"]==sum(v["status"]=="PASS" for v in m["rows"].values()) and
                m["first"]==sum(bool(v.get("first_proposal")) for v in m["rows"].values()),"totals mismatch")
        reports.append(dict(model=m["identity"]["model"],first=m["first"],passed=m["passed"]))
    return dict(scores=reports,inference="NOT_RUN",scope="stored response grading only",status="HOLD")
