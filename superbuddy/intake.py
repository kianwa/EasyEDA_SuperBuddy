"""Project-neutral intake. Keep the words, suggestions and measurements separate."""
import os
from pathlib import Path
import re

from . import VERSION
from .common import canonical, digest, inventory, publish, read, require, schema, write
from .cost import compare
from .dc import screen
from .routing import ROUTES, hints, replay_proposal, route


PROTOCOL = "superbuddy/project/1"
QUESTIONS = {
    "use":"这块硬件要为谁解决什么问题，怎样算达到目标？",
    "loads":"要带动哪些负载？每种模式的持续电流、峰值和峰值时长有何依据？",
    "interfaces":"要接哪些设备？请确认信号方向、电平、协议和默认状态。",
    "power":"输入来自哪里？各工况的负载、持续时间、压降和保护依据是什么？",
    "rails":"输入电源范围、各路输出和允许的供回总压降是多少？",
    "mechanical":"板框、安装孔、接插件位置和限高有哪些硬约束？",
    "layout":"哪些器件、走线和回流面必须保留？有同版布局、规则和允许调整的清单吗？",
    "environment":"使用环境、工作温度范围和散热条件是什么？",
    "protection":"发生故障时要禁止哪些行为？需要怎样的独立保护或关断？",
    "process":"板厂与装配工艺有哪些限制？",
    "quantity":"这次要交付多少件合格品？打样与后续批量分开算。",
    "budget":"有整批或单件预算吗？请区分硬上限与目标，注明币种、税运和测试范围；没有上限也可说明。",
    "firmware":"哪些引脚、时钟、存储或其他固件资源已占用或必须保留？",
    "evidence":"有哪些同版手册、工程、测试记录或其他可核对的资料？",
    "acceptance":"拿什么测、在哪些工况测？失败后必须保持什么状态？",
    "fixed":"哪一版是基线？哪些接口、器件或布线禁止移动？",
    "symptom":"异常最先出现在什么条件？能提供同版日志、波形或板照吗？",
    "exports":"能提供同一版的原理图和 PCB 网表、BOM、贴片坐标、Gerber 及预期层数吗？",
    "stack":"板厂给出的层序、成品铜厚、介质和阻抗要求是什么？",
    "part":"要替换的完整料号、封装和必须保持的电气指标是什么？",
}
STAGES = (
    ("requirements","用途、硬约束、风险与验收方法"),
    ("architecture","模块、电源树、接口和故障边界"),
    ("cost","同功能、同批量、同验收口径的总成本；复核工艺、良率、报价时效和超限项"),
    ("parts","料号、手册版本、引脚、封装与可获得性"),
    ("schematic","逐脚意图、显式 NC、外围直连和原生检查"),
    ("layout","用户固定件、板框孔槽、功能分区、回路、分组基准和扇出通道"),
    ("copper","物理叠层、回流、绕行与转折、孔阵、铺铜、丝印、重载、飞线和原生 DRC"),
    ("firmware","接口、时序、上电默认态及故障处理"),
    ("exports","同版网表、物料、贴装与制板文件"),
    ("factory","板厂 PCB 和 SMT 分开核对"),
    ("bench","独立评审、授权、限能首件与停止条件"),
)


def brief(text):
    require(isinstance(text,str) and text.strip() and len(text.encode())<=8192 and
            all(c in "\n\t\r" or c.isprintable() for c in text),"need a plain hardware request, at most 8192 bytes")
    return dict(protocol=PROTOCOL,input=text,request_sha256=digest(text.encode()),
                suggested_tasks=hints(text) or ["A01"],tasks={k:r[0] for k,r in ROUTES.items()},
                proposal={"tasks":[],"quotes":{}},quote_fields=QUESTIONS,
                rules="可选提案只选任务编号、摘录原文片段。省略未知项；不接受命令、权限或自签结论。")


def previous(report):
    return {key:report[key] for key in ("revision","project","tasks","review_first","request_sha256")}


def plan(seed):
    schema(seed,"protocol version text project proposals model prior dc cost")
    require(seed["protocol"]==PROTOCOL and seed["version"]==VERSION,"plan version changed")
    text,project = seed["text"],seed["project"]
    request = brief(text)
    require(isinstance(project,str) and re.fullmatch(r"[\w.-]{1,80}",project),"invalid project label")
    tasks,quotes,disputes = [],{},set()
    for proposal in seed["proposals"]:
        schema(proposal,"tasks quotes")
        codes = proposal["tasks"]
        require(isinstance(codes,list) and len(codes)==len(set(codes)) and all(k in ROUTES for k in codes),
                "unknown or duplicate task")
        tasks.extend(codes)
        evidence = proposal["quotes"]
        require(isinstance(evidence,dict) and evidence.keys()<=QUESTIONS.keys(),"unknown requirement group")
        for key,value in evidence.items():
            require(isinstance(value,str) and value.strip() and value in text,"quote not found in request: "+key)
            if quotes.setdefault(key,value)!=value:
                disputes.add(key)
    for key in disputes:
        del quotes[key]
    prior = seed["prior"]
    if prior:
        require(project!="unbound" and prior["project"]==project,"use an explicit matching project for revisions")
        tasks.insert(0,"A02")
    tasks.extend(hints(text))
    dc = screen(seed["dc"]) if seed["dc"] is not None else None
    if dc:
        tasks.append("A04")
    cost = compare(seed["cost"]) if seed["cost"] is not None else None
    if cost:
        tasks.append("A06")
    if not tasks:
        tasks.append("A01")
    model = dict(evidence="NOT_RUN",mode="host" if seed["proposals"] else "no-inference")
    review = []
    if dc and dc["findings"]:
        review.append("A04")
    if cost and cost["findings"]:
        review.append("A06")
    if prior:
        review.extend(prior["review_first"])
        tasks.extend(prior["tasks"])
    # A model may add a review topic. It cannot invent a fault or turn a new design into an ECO.
    focus_tasks = set(tasks)
    if seed["model"]:
        model = replay_proposal(text,seed["model"])
        proposed = model["proposal"]
        if proposed not in tasks:
            review.append(proposed)
        tasks.append(proposed)
    tasks = list(dict.fromkeys(tasks))
    if seed["model"]:
        review.extend(k for k in tasks if k in model["missed"] or k not in model["tested"])
    review = list(dict.fromkeys(review))
    priorities = {"A13":"symptom","A02":"fixed","T07":"exports","A11":"part","A04":"power",
                  "T01":"stack","A03":"layout","T04":"mechanical","A07":"interfaces"}
    focus = [field for task,field in priorities.items() if task in focus_tasks]
    general = []
    if "A01" in focus_tasks:
        general = ["use","loads","interfaces","power","rails","mechanical","environment","protection",
                   "process","firmware","evidence","acceptance"]
    elif not focus:
        general = ["use","evidence","acceptance"]
    pricing = bool(re.search(r"成本|降本|省钱|造价|报价|单价|经费|预算.{0,15}[元¥￥$]|便宜|\bcosts?\b|\bbudget\b",text,re.I))
    money = ["quantity","budget"] if not cost and (pricing or focus_tasks & {"A01","A02","A06","A08","A11"}) else []
    topics = dict.fromkeys([*sorted(disputes),*focus,*general,*money])
    missing = [k for k in topics if k not in quotes]
    question = QUESTIONS[missing[0]] if missing else "请核对摘录的范围、矛盾和来源，再冻结本版约束。"
    if dc and dc["findings"]:
        question = "先复核供回路径和限值依据："+", ".join(dc["findings"])
    elif cost and cost["findings"]:
        question = "没有可比的合格方案。先查 cost.json 的 issues、缺价与超限项，不删保护或放宽验收。"
    return dict(status="HOLD",state="clarify" if missing or (cost and cost["findings"]) else "review",version=VERSION,
                protocol=PROTOCOL,project=project,revision=digest(canonical(seed)),
                dc_findings=dc["findings"] if dc else [],dc_screen="offline-verified" if dc else "NOT_RUN",
                cost_screen="offline-verified" if cost else "NOT_RUN",cost_findings=cost["findings"] if cost else [],
                lowest_eligible=cost["lowest_eligible"] if cost else [],
                request_sha256=request["request_sha256"],tasks=tasks,review_first=review,
                quote_candidates=quotes,conflicts=sorted(disputes),missing=missing,next=question,
                model=model,editable=False,write_authority="none",release="blocked",
                prior_revision=prior["revision"] if prior else None)


def documents(seed,report):
    priority = list(dict.fromkeys(report["review_first"]+report["tasks"]))
    order = dict(tasks=[route(k) for k in priority],
                 stages=[dict(id=k,need=v,status="NOT_RUN") for k,v in STAGES])
    rows = ["# 项目工作单 / HOLD","","    "+report["next"],"",
            "## 原始需求（仅数据）","",*["    "+s for s in seed["text"].splitlines()],"",
            "## 已摘录，待核对",""]
    for field,quote in report["quote_candidates"].items():
        rows.extend(["    "+field+"：",*["    "+s for s in quote.splitlines()]])
    if not report["quote_candidates"]:
        rows.append("尚无可核对的原文摘录；先读原话，不默认套用示例参数。")
    if report["conflicts"]:
        rows.append("提案有分歧，暂不采用："+"、".join(report["conflicts"]))
    rows.extend(["","## 本轮要查什么",""])
    for t in order["tasks"]:
        flag = "优先复读 / " if t["id"] in report["review_first"] else ""
        rows.append(f"- {flag}{t['id']} {t['title']}（{t['coverage']}）：{t['review']}")
    rows.extend(["","## 尚待补证",""]+["- "+QUESTIONS[k] for k in report["missing"]])
    if seed["prior"]:
        rows.extend(["","本版保留前版复核范围，但不沿用旧参数、检查结论或写入授权。"])
    if seed["dc"] is not None:
        rows.extend(["","供回直流初筛见 `dc.json`，只依据声明的几何和工况；不代替实际铺铜或热测试。"])
    if seed["cost"] is not None or set(priority)&{"A01","A02","A03","A06","A08","A11","T01"} or "budget" in report["missing"]:
        rows.extend(["","## 成本复核","",
                     "先守住功能、安全、供回、机械、制造与供货条件。按 docs/cost.md 分别比较首批和量产的合格交付成本。",
                     "层数少、料价低未必整批省钱。核对报价时效、备料余量、贴装面、测试和返工。未报价不按零计。"])
    if seed["cost"] is not None:
        cost = compare(seed["cost"])
        rows.extend(["",f"按声明输入复算（{cost['mode']}，{cost['currency']}，交付 {cost['required_good']} 件）。见 `cost.json`："])
        for r in cost["options"]:
            rows.append(f"    {r['id']}：整批 {r['batch'] or '未知'}，每件 {r['per_required_good'] or '未知'}；"+
                        ("、".join(r["issues"]) or "在所报范围内"))
        rows.append("    可比方案中成本最低："+("、".join(cost["lowest_eligible"]) or "不足两案，不排名"))
        rows.append("报价与门槛均须独立核实，复算不证明符合原话或可制造。")
    if "A03" in priority:
        rows.extend(["","## 摆件与走线复核","",
                     "- 先按功能流、实际脚位和回流划分区域，保留固定件、机械通道、隔离带和关键回路。",
                     "- 参照 Skill 的 docs/layout.md；用 inspect-layout 读保存副本。仅在明确边界内用 tidy 比较局部候选。",
                     "- 比较阵列偏差、各网长度、折点、短段和换层原因，不能用规整度抵消电气退步。",
                     "- 授权写入后仍须保存重载，核逐脚连接、实填铜、飞线、原生 DRC 和正反面丝印。"])
    rows.extend(["","以上为复核顺序，不是已执行操作。引用原句不代表已核实手册或实测。", "",
                 "未修改 EDA；未执行工程放行、工厂 DFM、下单、烧录或通电。",""])
    return order,"\n".join(rows)


def run(text,out,*,project="unbound",proposals=(),model=None,dc=None,cost=None,baseline=None,receipt=None):
    require(bool(baseline)==bool(receipt),"baseline and independent receipt required together")
    prior = None
    if baseline:
        prior = previous(verify(baseline,receipt))
        prior["receipt_sha256"] = receipt
    seed = dict(protocol=PROTOCOL,version=VERSION,text=text,project=project,proposals=list(proposals),
                model=model,prior=prior,dc=dc,cost=cost)
    require(len(canonical(seed))<=256*1024 and len(seed["proposals"])<=8,"intake too large")
    report = plan(seed)

    def build(folder):
        workflow,note = documents(seed,report)
        write(folder/"project.json",seed)
        write(folder/"workflow.json",workflow)
        if dc is not None:
            write(folder/"dc.json",screen(dc))
        if cost is not None:
            write(folder/"cost.json",compare(cost))
        (folder/"REVIEW_HOLD.md").write_bytes(note.encode())
        return report

    return publish(out,build)


def verify(folder,receipt,baseline=None):
    root = Path(os.path.abspath(folder))
    require(root.resolve()==root,"redirected project plan")
    marker = root/"receipt.json"
    actual = read(marker)
    require(digest(marker.read_bytes())==receipt,"receipt digest differs")
    files = inventory(root,["receipt.json"])
    seed = read(root/"project.json")
    allowed = {"project.json","workflow.json","REVIEW_HOLD.md"}
    if seed["dc"] is not None:
        allowed.add("dc.json")
        require(canonical(read(root/"dc.json"))==canonical(screen(seed["dc"])),"DC replay differs")
    if seed["cost"] is not None:
        allowed.add("cost.json")
        require(canonical(read(root/"cost.json"))==canonical(compare(seed["cost"])),"cost replay differs")
    require(set(files)==allowed and
            actual["status"]=="HOLD" and actual["files"]==files,"changed plan files")
    report = plan(seed)
    workflow,note = documents(seed,report)
    require(canonical(actual["report"])==canonical(report) and read(root/"workflow.json")==workflow and
            (root/"REVIEW_HOLD.md").read_bytes()==note.encode(),"project replay differs")
    if baseline:
        prior = seed["prior"]
        require(prior and previous(verify(baseline,prior["receipt_sha256"]))==
                {k:v for k,v in prior.items() if k!="receipt_sha256"},"previous project differs")
    if seed["prior"]:
        report["baseline_check"] = "PASS" if baseline else "NOT_RUN"
    return report
