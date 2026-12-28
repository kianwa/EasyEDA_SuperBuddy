"""Advisory task selection. Neither a match nor a model can enable an editor operation."""
import re

from . import VERSION
from .common import ROOT, canonical, digest, parse, read, require, schema, write
from .models import LocalModel, prompt_bytes


# Topic, coverage of the full reference direction, next evidence, optional signals in a request.
ROUTES = {
    "A01": ("许愿式硬件开发","部分","先确定使用场景、输入输出、禁止行为和验收方法。",
            r"从零|设计一|想做|做一个|做一块|搭建|build a|design a|new project"),
    "A02": ("AI 辅助工程改版","部分","冻结前版、保留区域和不能改的接口，列出差异与回归项。",
            r"改版|迭代|换用|替换|升级|降本|改为|不动|\beco\b|revision|redesign"),
    "A03": ("Layout 工程师 AI 助手","部分","冻结接口、禁区和关键回路；先核连接与间距，再比较分组对齐、绕行、转折、过孔和丝印。",
            r"布局|布线|摆放|摆件|排布|排版|对齐|美观|美化|丝印|扇出|铺铜|板框|走线|过孔|layout|routing|floorplan|placement|silkscreen|tidy"),
    "A04": ("电源设计 AI 助手","部分","按电源轨核实输入范围、连续和峰值负载、持续时间、供回总压降与保护。",
            r"电源|电流|压降|供电|功率|电池|稳压|降压|上电时序|power|current|converter|\d\s*m?[av](?![a-z])"),
    "A05": ("AI 辅助电路仿真","规划","需要有来源的器件模型、激励、工况与测点；不得用估算冒充波形。",
            r"spice|电路仿真|瞬态仿真|蒙特卡洛|monte carlo|simulate circuit"),
    "A06": ("AI 辅助 DFM 检查","部分","分别索取 PCB、SMT 工艺和同版报告，核钢网、阻焊桥与贴装方向。",
            r"dfm|smt|制造|贴片|打样|审厂|投板|钢网|阻焊|装配|fabrication|assembly"),
    "A07": ("嵌入式开发 AI 助手","部分","核 MCU 引脚复用、电平、时钟、中断、上电默认态及失联行为。",
            r"固件|驱动程序|主控|单片机|嵌入式|firmware|gpio|bsp|mcu|spi\b|i[2²]c|uart"),
    "A08": ("窄域量产级板卡端到端自动设计 Agent","规划","需要明确产品族、工艺窗口、试产良率及失效判据。",
            r"量产|批量生产|mass production"),
    "A09": ("跨手册深度语义与电气安全裕量审查 Agent","部分","列型号、页码和工作条件，复核电压域、反灌、降额和绝对最大值。",
            r"手册|降额|裕量|耐压|电平|跨域|反灌|datasheet|derating|margin"),
    "A10": ("复杂芯片手册零容错建库与规则提取工厂","规划","需要引脚表、顶底视图、推荐焊盘和独立复核，不凭图片建库。",
            r"建库|规则提取|封装生成|library creation|footprint generation"),
    "A11": ("供应链断供替代与同源多变体工程自动重构 Agent","部分","列齐后缀、额定值、变体、脚位、封装和有时间戳的库存依据。",
            r"断供|缺货|停产|替代|换料|多变体|国产化|substitut|obsolete|stock|variant"),
    "A12": ("历史工程资产挖掘与复杂子系统跨板移植 Agent","规划","标记可复用子电路来源、许可、接口、负载差异和待重验条件。",
            r"跨板|移植|历史工程|复用模块|reuse|port subsystem"),
    "A13": ("首板故障反推与软硬物理联合诊断 Agent","部分","先隔离风险，收集同版波形、日志和故障条件，列互斥假设与鉴别证据。",
            r"故障|首板|死机|不亮|异常复位|乱码|诊断|debug|diagnos|fault|freezes|won.t start"),
    "T01": ("叠层与阻抗规划助手","部分","核铜层顺序、厚度、介质、参考面与回流连续性；阻抗需板厂叠层。",
            r"叠层|层叠|阻抗|多层|(?:\d+|[二两四十六八]+)\s*层|stackup|impedance|multi[ -]?layer|\d[ -]?layer|return plane"),
    "T02": ("DDR 布线调优助手","规划","需要字节组、拓扑、时序窗口及等长约束。",r"ddr|fly.by|字节组"),
    "T03": ("SI/PI 仿真分析助手","规划","需要通道与封装模型、参考面、测量端口及目标阻抗。",
            r"信号完整性|电源完整性|眼图|s 参数|\b(?:si|pi|pdn)\b|integrity"),
    "T04": ("板壳结构协同助手","规划","核外壳坐标原点、限高、接插件开孔、板边与公差链。",
            r"板壳|外壳|限高|开孔|结构干涉|enclosure|clearance to case"),
    "T05": ("高密度 BGA 自动扇出与约束驱动的 ECO 局部重布线引擎","规划","需要球位图、逃逸空间、盘中孔能力、锁定区域和规则。",
            r"bga|局部重布|盘中孔|fanout"),
    "T06": ("板级电—热—EMI 物理场快速求解与版图优化工具","规划","需要损耗分布、热边界与实测频谱，直流损耗不代表温升。",
            r"热仿真|热点|温升|物理场|电磁|散热|\bemi\b|thermal"),
    "T07": ("制造几何反向提取与生产包全等价核验引擎","部分","核两份网表、BOM、贴片坐标、铜层和钻孔文件；另需 CAM 几何反查。",
            r"gerber|bom|坐标|生产包|制造文件|网表|钻孔|netlist|pick.and.place"),
    "T08": ("高密度板可测性（DFT）求解与自动化针床测试治具生成系统","规划","需要测试点、禁探区、探针参数和覆盖目标。",
            r"针床|dft|探针|治具|可测性|test point"),
    "T09": ("大规模硬件工程语义图底座、声明式硬件 DSL 与事务级 MCP/SDK","部分","核对象身份、快照、变更范围和回读一致性；收据不提供事务回滚。",
            r"\b(?:mcp|dsl|sdk)\b|语义图|事务"),
    "T10": ("异构工业 EDA 工程全保真双向编译与供应链自动映射引擎","规划","需要两端格式、库映射和往返损失清单。",
            r"kicad|altium|cadence|跨\s*eda|异构|格式迁移"),
}


def route(code):
    title,coverage,review,_ = ROUTES[code]
    return dict(id=code,title=title,coverage=coverage,review=review,execution="NOT_RUN")


def hints(text):
    return [k for k,(_,_,_,pattern) in ROUTES.items() if pattern and re.search(pattern,text,re.I)]


# The local model chooses one review topic, not electrical values, limits or permissions.
LABELS = dict(zip(("design","revise","layout","power","simulation","manufacturing","firmware","production",
                   "datasheets","library","replacement","reuse","diagnosis","stackup","DDR","integrity",
                   "enclosure","BGA","thermal","exports","DFT","DSL","conversion"),ROUTES,strict=True))
MENU = ("A01 create hardware, A02 revise, A03 layout, A04 power, A05 SPICE, A06 DFM, "
        "A07 firmware, A08 mass production, A09 datasheet review, A10 library, A11 part replacement, "
        "A12 reuse, A13 diagnose, T01 stackup, T02 DDR, T03 SI/PI, T04 enclosure, T05 BGA, "
        "T06 thermal/EMI, T07 manufacturing files, T08 DFT, T09 DSL, T10 cross-EDA")
PROMPTS = {"base":"Select the primary hardware task. "+MENU,
           "guided":"Classify the requested action, not just a mentioned component. "+MENU+
                    '\nExample: Find the cause of an intermittent reset. {"task":"A13"}'
                    '\nExample: Verify footprints in assembly exports. {"task":"T07"}',
           "named":"Classify a PCB request by the user's main goal. Choose one of: "+", ".join(LABELS)+
                   '. Return JSON, for example {"task":"enclosure"}.'}


def grammar(mode):
    choices = LABELS if mode=="named" else ROUTES
    return r'root ::= "{\"task\":\"" ('+" | ".join(f'"{k}"' for k in choices)+r') "\"}"'


def suggested(answer,mode):
    key = schema(answer,"task")["task"]
    if mode=="named":
        return LABELS[key]
    require(key in ROUTES,"unknown routing task")
    return key


def calibration_suite():
    samples = read(ROOT/"examples/routes.json")
    require(len({s["task"] for s in samples})==len(samples)>0 and all(s["task"] in ROUTES for s in samples),
            "need distinct routing cases")
    return samples,digest(canonical([VERSION,LABELS,[grammar(k) for k in PROMPTS],PROMPTS,samples]))


def score(record):
    samples,suite = calibration_suite()
    schema(record,"version suite_sha256 models")
    require(record["suite_sha256"]==suite and record["version"]==VERSION,"routing benchmark changed")
    reports = []
    seen = set()
    for result in record["models"]:
        identity = schema(result["identity"],"model gguf_sha256 runner_sha256 context threads")
        require(all(re.fullmatch("[a-f0-9]{64}",identity[k]) for k in ("gguf_sha256","runner_sha256")),
                "invalid model or runtime digest")
        require(identity["gguf_sha256"] not in seen and set(result["calls"])==set(PROMPTS),"duplicate or incomplete run")
        seen.add(identity["gguf_sha256"])
        misses = {}
        for mode,system in PROMPTS.items():
            failed = []
            for sample,call in zip(samples,result["calls"][mode],strict=True):
                require(call["prompt_sha256"]==digest(prompt_bytes(system,sample["text"])),"changed routing prompt")
                if suggested(parse(call["raw"]),mode)!=sample["task"]:
                    failed.append(sample["task"])
            misses[mode] = failed
        # A different prompt must fix at least one case without losing another.
        eligible = [mode for mode in PROMPTS if set(misses[mode])<=set(misses["base"])]
        use = min(eligible,key=lambda mode:len(misses[mode]))
        reports.append(dict(identity=identity,total=len(samples),missed=misses,selected=use))
    require(reports,"missing routing results")
    return reports


def calibrate(runner,paths,dest):
    samples,suite = calibration_suite()
    results = []
    for path in paths:
        model = LocalModel(runner,path)
        calls = {key:[model.ask(system,c["text"],grammar(key))[1] for c in samples]
                 for key,system in PROMPTS.items()}
        results.append(dict(identity=model.identity,calls=calls))
    record = dict(version=VERSION,suite_sha256=suite,models=results)
    reports = score(record)
    write(dest,record)
    return dict(status="HOLD",scores=reports,scope="routing only, not design accuracy")


def policy(identity,record):
    for result in score(record) if record is not None else ():
        if result["identity"]==identity:
            mode = result["selected"]
            missed = result["missed"][mode]
            tested = [s["task"] for s in calibration_suite()[0]]
            return dict(mode=mode,missed=missed,tested=tested,evidence="replayed-routing-cases")
    return dict(mode="base",missed=[],tested=[],evidence="NOT_RUN")


def local_proposal(text,runner,model_path,calibration):
    model = LocalModel(runner,model_path)
    record = read(calibration)
    mode = policy(model.identity,record)["mode"]
    _,call = model.ask(PROMPTS[mode],text,grammar(mode))
    return dict(identity=model.identity,call=call,calibration=record)


def replay_proposal(text,item):
    schema(item,"identity call calibration")
    result = policy(item["identity"],item["calibration"])
    mode,call = result["mode"],item["call"]
    require(call["prompt_sha256"]==digest(prompt_bytes(PROMPTS[mode],text)),"request/prompt mismatch")
    result["proposal"] = suggested(parse(call["raw"]),mode)
    return result
