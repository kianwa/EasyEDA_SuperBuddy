#!/usr/bin/env python3
"""EasyEDA_SuperBuddy. Engineering assistance only, no automatic board edits or release."""
import argparse
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from superbuddy import PROTOCOL, VERSION
from superbuddy.bridge import listen, observe, pack
from superbuddy.common import ROOT, digest, new_output, read, require, write
from superbuddy.evaluation import augmentation, cases, curate, evaluate, fixture, replay
from superbuddy.flow import run, verify
from superbuddy.handoff import compact
from superbuddy.intent import brief, reconcile
from superbuddy.models import LocalModel
from superbuddy.runtime import doctor


def simulate(dest,editable):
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


def selfcheck():
    capabilities = doctor()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        pack(base/"EasyEDA_SuperBuddy.eext")
        simulate(base,False)
    return dict(status="HOLD",version=VERSION,protocol=PROTOCOL,fixtures="PASS",archive="PASS",
                scope="plan-only local checks; no inference, client or factory",capabilities=capabilities)


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version",action="version",version=VERSION)
    choices = cli.add_subparsers(dest="cmd",required=True)
    choices.add_parser("doctor",help="本机能力探测").add_argument("--eda",action="store_true",help="只读 easyeda health")
    choices.add_parser("selfcheck",help="离线规则和扩展包冒烟，不调用模型")
    intro = choices.add_parser("brief",help="获取模型提案契约")
    plan = choices.add_parser("run",help="从宿主提案或本机模型生成候选")
    for p in (plan,intro):
        p.add_argument("text",nargs="?")
        p.add_argument("--text-file",type=Path)
    plan.add_argument("--proposal",action="append",type=Path,help="宿主 JSON；可多次指定以交叉核对")
    plan.add_argument("--profile",type=Path,default=ROOT/"examples/bridge.json")
    plan.add_argument("--baseline",type=Path)
    plan.add_argument("--receipt",help="从上次会话独立保留的 SHA-256")
    matrix = choices.add_parser("matrix",help="同一版本、同组案例真实运行本机模型")
    for p in (matrix,plan):
        p.add_argument("--model",type=Path,action="append",help="本地 GGUF 绝对路径")
        p.add_argument("--runner",type=Path,help="已审核的 llama-completion 绝对路径")
        p.add_argument("--augment",type=Path,help="仅取第一条合规的合成样本做上下文增强")
    bench = choices.add_parser("demo",help="六例确定性回放；不冒充模型验证")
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
        report = verify(a.folder,a.receipt,a.baseline)
        result = report if a.cmd=="verify" else compact(a.folder,report,a.baseline)
        if (a.folder/"eco.json").is_file():
            result["baseline_check"] = "PASS" if a.baseline else "NOT_RUN"
        return result
    if a.cmd=="replay":
        return replay(a.matrix,a.augment)
    if a.cmd=="curate":
        return curate(a.input,a.out)
    if a.cmd in ("brief","run"):
        require(bool(a.text)!=bool(a.text_file),"give one sentence or --text-file")
        if a.text_file:
            require(a.text_file.stat().st_size<=8192,"intake too large")
            a.text = a.text_file.read_text(encoding="utf-8-sig").strip()
        seed = brief(a.text)
        if a.cmd=="brief":
            return seed
    editable = not a.plan_only
    a.out = new_output(a.out)
    if a.cmd=="demo":
        a.out.mkdir()
        return simulate(a.out,editable)
    require(bool(a.model)==bool(a.runner) and not (a.augment and not a.model),"--model and --runner go together")
    if a.cmd=="run":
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
        report = execute(parser().parse_args())
        print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))
        if report.get("conflicts") or any(t["passed"]!=t["total"] for t in report.get("tests",[])):
            return 1
        return 0
    except (ValueError,KeyError,OSError,TypeError,AttributeError,IndexError,ImportError,
            ArithmeticError,subprocess.SubprocessError,zipfile.BadZipFile,asyncio.TimeoutError) as exc:
        print(json.dumps(dict(status="HOLD",error=type(exc).__name__,reason=str(exc)),ensure_ascii=False))
        return 2


if __name__=="__main__":
    sys.exit(main())
