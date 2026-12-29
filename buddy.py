#!/usr/bin/env python3
"""EasyEDA_SuperBuddy. Engineering assistance only, no automatic board edits or release."""
import argparse
import asyncio
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from superbuddy import VERSION, cost, dc, delivery, intake, layout, routing, tidy
from superbuddy.bridge import listen, observe, pack
from superbuddy.common import ROOT, digest, new_output, read, require, write
from superbuddy.evaluation import augmentation, cases, curate, evaluate, fixture, replay
from superbuddy.flow import run, verify
from superbuddy.handoff import compact
from superbuddy.intent import brief as fixture_brief, reconcile
from superbuddy.models import LocalModel
from superbuddy.runtime import doctor


def regression(dest,editable):
    outputs = {}
    for c in cases():
        key = c["id"]
        opts = dict(baseline=dest/"normal",receipt=outputs["normal"]["receipt_sha256"]) if key=="eco" else {}
        info = run(c["text"],fixture(c),dest/key,editable=editable,**opts)
        report = verify(dest/key,info["receipt_sha256"],opts.get("baseline"))
        require(report["state"]==c["state"] and report.get("selected")==c["selected"],"unexpected result: "+key)
        outputs[key] = dict(state=report["state"],selected=report.get("selected"),
                            editable=report["editable"],receipt_sha256=info["receipt_sha256"])
    return dict(status="HOLD",inference="NOT_RUN",source="synthetic fixture replay",cases=outputs,
                read_first="每个子目录先看 preview/summary.svg 和 REVIEW_HOLD.md")


def simulate(dest):
    sample = "设计一个电池供电的土壤湿度记录器，通过蓝牙读取，板框 35 x 28 mm。"
    host = read(ROOT/"examples/host.json")
    result = intake.run(sample,dest,project="sensor",proposals=[host])
    check = intake.verify(dest,result["receipt_sha256"])
    require("A04" in check["tasks"] and not check["editable"],"project plan check failed")
    return dict(result,source="synthetic host proposal",read_first="REVIEW_HOLD.md")


def selfcheck():
    capabilities = doctor()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        pack(base/"EasyEDA_SuperBuddy.eext")
        simulate(base/"sensor")
        regression(base,False)
        routing.score(read(ROOT/"evidence/routing.json"))
        require(dc.screen(read(ROOT/"examples/distribution.json"))["findings"]==["GND/return: VIA_PEAK_LIMIT"],
                "DC regression failed")
        require(cost.compare(read(ROOT/"examples/cost.json"))["lowest_eligible"]==["one-side"],
                "batch cost regression failed")
        trial = tidy.run(read(ROOT/"examples/layout.json"),base/"layout")
        check = tidy.verify(base/"layout",trial["receipt_sha256"])
        require(check["after"]["length_mm"]<check["before"]["length_mm"] and
                check["after"]["bends"]<check["before"]["bends"],"layout regression failed")
    return dict(status="HOLD",version=VERSION,protocol=intake.PROTOCOL,fixtures="PASS",archive="PASS",
                project_plan="PASS",routing_replay="PASS",layout_replay="PASS",cost_screen="PASS",
                scope="plan-only local checks; no inference, client or factory",capabilities=capabilities)


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version",action="version",version=VERSION)
    choices = cli.add_subparsers(dest="cmd",required=True)
    choices.add_parser("doctor",help="本机能力探测").add_argument("--eda",action="store_true",help="只读 easyeda health")
    choices.add_parser("selfcheck",help="离线规则和扩展包冒烟，不调用模型")
    catalog = choices.add_parser("tasks",help="查看 13+10 个任务的现有覆盖和下一项证据")
    catalog.add_argument("id",nargs="?",choices=list(routing.ROUTES))
    intro = choices.add_parser("brief",help="获取通用硬件项目提案格式")
    project = choices.add_parser("run",help="从任意项目需求生成可复核工作单，不自动改板")
    project.add_argument("--project",default="unbound",help="本地项目代号；前后版须同名")
    project.add_argument("--model",type=Path,help="可选本机 GGUF，默认由宿主 Agent 理解需求")
    project.add_argument("--runner",type=Path)
    project.add_argument("--calibration",type=Path,help="本机分流校准记录，默认匹配随包实测记录")
    project.add_argument("--dc",type=Path,help="同版供电与回流路径数据，随工作单保存和复算")
    project.add_argument("--cost",type=Path,help="同批次同交付口径的成本输入，随工作单保存和复算")
    project.add_argument("--out",type=Path,required=True)
    choices.add_parser("demo",help="离线跑一份通用项目工作单").add_argument("--out",type=Path,required=True)
    calibrate = choices.add_parser("calibrate",help="同题实测本机模型的三种任务分流提示")
    calibrate.add_argument("--runner",type=Path,required=True)
    calibrate.add_argument("--model",type=Path,action="append",required=True)
    calibrate.add_argument("--out",type=Path,required=True)
    scores = choices.add_parser("scores",help="从原始输出复评任务分流，不调用模型")
    scores.add_argument("file",nargs="?",type=Path,default=ROOT/"evidence/routing.json")
    power = choices.add_parser("dc",help="复算供电和回流压降、损耗、接触和过孔余量")
    power.add_argument("file",type=Path)
    pricing = choices.add_parser("cost",help="比较满足约束的整批成本与每件合格交付成本，不联网或询价")
    pricing.add_argument("file",type=Path)
    pricing.add_argument("--out",type=Path,help="另存到新 JSON 文件")
    inspect = choices.add_parser("inspect-layout",help="只读统计保存的 .epcb2 文件中的摆件、走线和过孔")
    inspect.add_argument("file",type=Path)
    inspect.add_argument("--groups",type=Path,help="明确的器件阵列和间距基准")
    inspect.add_argument("--short-mm",type=float,default=0.1,help="短段复核提示阈值，不是工艺限值")
    inspect.add_argument("--out",type=Path,help="另存到新 JSON 文件")
    tidy_cmd = choices.add_parser("tidy",help="离线比较单层局部窗口，生成可复验的摆件与走线建议")
    tidy_cmd.add_argument("file",type=Path)
    tidy_cmd.add_argument("--out",type=Path,required=True)
    delivery_check = choices.add_parser("audit",help="只读核对 JLCEDA 网表、物料、坐标和 Gerber 包结构")
    for name in ("sch","pcb","bom","pnp","gerber","pins","board"):
        delivery_check.add_argument("--"+name,type=Path,required=name not in ("pins","board"))
    delivery_check.add_argument("--layers",type=int,required=True)
    delivery_check.add_argument("--out",type=Path,help="另存到新 JSON 文件")
    legacy = choices.add_parser("fixture-brief",help="内部回归：固定拓扑提案格式")
    plan = choices.add_parser("fixture-run",help="内部回归：固定拓扑候选与改版")
    for p in (project,plan,intro,legacy):
        p.add_argument("text",nargs="?")
        p.add_argument("--text-file",type=Path)
    for p in (project,plan):
        p.add_argument("--proposal",action="append",type=Path,help="宿主 JSON；可多次指定以交叉核对")
        p.add_argument("--baseline",type=Path)
        p.add_argument("--receipt",help="从上次会话独立保留的 SHA-256")
    plan.add_argument("--profile",type=Path,default=ROOT/"examples/bridge.json")
    matrix = choices.add_parser("matrix",help="内部回归：同一版本、同组六例真实运行本机模型")
    for p in (matrix,plan):
        p.add_argument("--model",type=Path,action="append",help="本地 GGUF 绝对路径")
        p.add_argument("--runner",type=Path,help="已审核的 llama-completion 绝对路径")
        p.add_argument("--augment",type=Path,help="仅取第一条合规的合成样本做上下文增强")
    bench = choices.add_parser("regression",help="内部回归：六例确定性回放，不调用模型")
    for p in (bench,plan,matrix):
        p.add_argument("--plan-only",action="store_true",help="缺构建器时显式只交设计声明与接口草案")
        p.add_argument("--out",type=Path,required=True,help="新目录，父目录须存在")
    audit = choices.add_parser("verify",help="复核原始文件与固定回执")
    context = choices.add_parser("context",help="验证后只显示紧凑上下文，改版时可列出变化文件")
    for p in (audit,context):
        p.add_argument("folder",type=Path)
        p.add_argument("--receipt",required=True)
        p.add_argument("--baseline",type=Path,help="同时验证前版收据和 ECO 变化")
    replay_cmd = choices.add_parser("replay",help="复核留存的模型打分，不推理")
    replay_cmd.add_argument("matrix",type=Path)
    replay_cmd.add_argument("--augment",type=Path,help="重建增强组提示所用的受审样本，默认使用随附样本")
    dataset = choices.add_parser("curate",help="按审核记录生成偏好 JSONL，不训练或上传")
    dataset.add_argument("input",type=Path)
    dataset.add_argument("--out",type=Path,required=True)
    choices.add_parser("pack",help="生成或核对附属扩展").add_argument("--out",type=Path,required=True)
    offline = choices.add_parser("observe",help="核对本地另存的扩展摘要")
    offline.add_argument("file",type=Path)
    live = choices.add_parser("listen",help="限时接收一个指定文档的扩展摘要")
    live.add_argument("--out",type=Path,required=True)
    for p in (offline,live):
        p.add_argument("--project",required=True)
        p.add_argument("--doc",required=True)
        p.add_argument("--kind",choices=["pcb","sch"],required=True)
    return cli


def execute(a):
    if a.cmd=="selfcheck":
        return selfcheck()
    if a.cmd=="doctor":
        return doctor(a.eda)
    if a.cmd=="tasks":
        return dict(status="HOLD",tasks=[routing.route(k) for k in ([a.id] if a.id else routing.ROUTES)])
    if a.cmd=="calibrate":
        return routing.calibrate(a.runner,a.model,new_output(a.out))
    if a.cmd=="scores":
        return dict(status="HOLD",scores=routing.score(read(a.file)),inference="NOT_RUN")
    if a.cmd=="dc":
        return dc.screen(read(a.file))
    if a.cmd=="cost":
        result = cost.compare(read(a.file))
        if a.out:
            write(new_output(a.out),result)
        return result
    if a.cmd=="inspect-layout":
        result = layout.inspect(a.file,read(a.groups) if a.groups else None,a.short_mm)
        if a.out:
            write(new_output(a.out),result)
        return result
    if a.cmd=="tidy":
        report = tidy.run(read(a.file),a.out)
        tidy.verify(a.out,report["receipt_sha256"])
        return dict(report,read_first=["comparison.svg","REVIEW_HOLD.md"])
    if a.cmd=="audit":
        result = delivery.audit(a.sch,a.pcb,a.bom,a.pnp,a.gerber,a.layers,pins=a.pins,board=a.board)
        if a.out:
            write(new_output(a.out),result)
        return result
    if a.cmd=="demo":
        return simulate(a.out)
    if a.cmd in ("listen","curate") or (a.cmd=="pack" and not a.out.exists()):
        # Single-file exports must not modify an installation, a board, or a sealed result either.
        a.out = new_output(a.out)
    if a.cmd=="pack":
        require(a.out.suffix==".eext","extension must end in .eext")
        pack(a.out)
        return dict(status="HOLD",extension_sha256=digest(a.out.read_bytes()),native_import="NOT_RUN")
    if a.cmd in ("listen","observe"):
        if a.cmd=="observe":
            return observe(read(a.file,8192),a.project,a.doc,a.kind)
        result = asyncio.run(listen(a.project,a.doc,a.kind,
                             announce=lambda code:print("本机单次配对码:",code,file=sys.stderr,flush=True)))
        write(a.out,result["observation"])
        return result
    if a.cmd in ("verify","context"):
        if (a.folder/"window.json").is_file():
            require(not a.baseline,"layout window already includes the baseline")
            report = tidy.verify(a.folder,a.receipt)
            if a.cmd=="context":
                return {k:report[k] for k in ("status","state","selected","before","after","moved","rerouted")}
            return report
        if (a.folder/"project.json").is_file():
            report = intake.verify(a.folder,a.receipt,a.baseline)
            if a.cmd=="context":
                return {k:report[k] for k in ("status","revision","next","tasks","review_first","missing",
                                               "conflicts","dc_screen","dc_findings","cost_screen","cost_findings",
                                               "lowest_eligible","baseline_check") if k in report}
            return report
        report = verify(a.folder,a.receipt,a.baseline)
        result = report if a.cmd=="verify" else compact(a.folder,report,a.baseline)
        if (a.folder/"eco.json").is_file():
            result["baseline_check"] = "PASS" if a.baseline else "NOT_RUN"
        return result
    if a.cmd=="replay":
        return replay(a.matrix,a.augment)
    if a.cmd=="curate":
        return curate(a.input,a.out)
    if a.cmd in ("brief","run","fixture-brief","fixture-run"):
        require(bool(a.text)!=bool(a.text_file),"give one sentence or --text-file")
        if a.text_file:
            require(a.text_file.stat().st_size<=8192,"intake too large")
            a.text = a.text_file.read_text(encoding="utf-8-sig").strip()
        if a.cmd=="brief":
            return intake.brief(a.text)
        if a.cmd=="fixture-brief":
            return fixture_brief(a.text)
        if a.cmd=="run":
            intake.brief(a.text)
            require(bool(a.model)==bool(a.runner) and (a.model or not a.calibration),
                    "local calibration requires --model and --runner")
            out = new_output(a.out)
            proposals = [read(p,16384) for p in a.proposal or []]
            model = routing.local_proposal(a.text,a.runner,a.model,
                    a.calibration or ROOT/"evidence/routing.json") if a.model else None
            result = intake.run(a.text,out,project=a.project,proposals=proposals,model=model,dc=read(a.dc) if a.dc else None,
                                cost=read(a.cost) if a.cost else None,baseline=a.baseline,receipt=a.receipt)
            checked = intake.verify(out,result["receipt_sha256"],a.baseline)
            return dict(checked,receipt_sha256=result["receipt_sha256"],read_first="REVIEW_HOLD.md")
    editable = not a.plan_only
    a.out = new_output(a.out)
    if a.cmd=="regression":
        a.out.mkdir()
        return regression(a.out,editable)
    require(bool(a.model)==bool(a.runner) and not (a.augment and not a.model),"--model and --runner go together")
    if a.cmd=="fixture-run":
        require(bool(a.proposal)!=bool(a.model),"provide host --proposal or local --model")
    models = [LocalModel(a.runner,m,augmentation(a.augment)) for m in a.model or []]
    if a.cmd=="matrix":
        return evaluate(models,a.out,editable)
    if models:
        require(len({m.identity["gguf_sha256"] for m in models})==len(models),"distinct models required")
        rows = [m.propose(a.text,read(a.profile)) for m in models]
        proposals = [p for p,_ in rows]
        trace = dict(mode="local",responses=[t for _,t in rows])
    else:
        proposals = [read(p,8192) for p in a.proposal]
        trace = dict(mode="host, provenance not attested",proposals=proposals)
    proposal,trace["conflicts"] = reconcile(a.text,proposals)
    result = run(a.text,proposal,a.out,profile=a.profile,editable=editable,
                 baseline=a.baseline,receipt=a.receipt,trace=trace)
    verify(a.out,result["receipt_sha256"],a.baseline)
    return dict(result,read_first=["preview/summary.svg","REVIEW_HOLD.md"])


def main():
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf8")
    try:
        args = parser().parse_args()
        report = execute(args)
        print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))
        if (report.get("conflicts") or report.get("dc_findings") or report.get("cost_findings") or
                (args.cmd in ("dc","cost","audit","observe","listen") and report.get("findings")) or
                any(t["passed"]!=t["total"] for t in report.get("tests",[]))):
            return 1
        return 0
    except (ValueError,KeyError,OSError,TypeError,AttributeError,IndexError,ImportError,
            ArithmeticError,csv.Error,subprocess.SubprocessError,zipfile.BadZipFile,asyncio.TimeoutError) as exc:
        print(json.dumps(dict(status="HOLD",error=type(exc).__name__,reason=str(exc)),ensure_ascii=False))
        return 2


if __name__=="__main__":
    sys.exit(main())
