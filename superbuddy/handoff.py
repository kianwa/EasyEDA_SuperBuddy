"""Keep the full work order on disk. Only send the model the next unresolved decision."""
from .common import canonical, read, require


STAGES = [
    ("requirements","用途、失效边界、启动和堵转，峰值持续时间及允许的供回总压降"),
    ("architecture","电源、负载、独立保护、控制和反馈分别说明；列出断线和重启反例"),
    ("parts","订货号、后缀、手册版页、顶视脚表、封装和装配工艺逐项核对"),
    ("schematic","保存完整脚表和显式 NC，核线端、跨页连接、ERC 和可读性"),
    ("manual_floorplan","用户确认板框、孔、接插件、散热区、朝向和不得移动的锚点"),
    ("copper","先供电和回流、再栅极和采样；重铺，复读平面裂缝、孔阵与最窄铜"),
    ("firmware","核电平、启动脚、采样比例、定时器与中断，演练反馈丢失和独立切断"),
    ("silk_cam","核正反面脚一和极性、标识、阻焊桥、钻铣、钢网、坐标与实际铜"),
    ("factory","同版记录 PCB 与 SMT 两类 DFM、工艺问题和厂方回复，禁止自动上传"),
    ("bench","独立评审后另行批准限能首件计划，记录压降、温度、失效响应和停止条件"),
]


def workflow(report):
    state = report["state"]
    stage = "requirements" if state in ("clarify","scope") else "architecture" if state=="rejected" else "parts"
    evidence = {"requirements":["request.json"]}
    if report.get("options"):
        evidence["architecture"] = ["power.json","profile.json"]
    if state=="candidate":
        evidence.update(parts=["BOM_HOLD.csv"],schematic=["design.json","checks.json"],
                        manual_floorplan=["design.json"],copper=["design.json","power.json"],
                        firmware=["firmware/interface.json"])
    order = [dict(id=key,need=need,status="candidate-unverified" if key in evidence else "NOT_RUN",
                  evidence=evidence.get(key,[])) for key,need in STAGES]
    return dict(protocol="superbuddy/work-order/1",revision=report["revision"],status="HOLD",
                next=stage,stages=order,anchor_authority="user",write_authority="none",
                unresolved=report["findings"])


def compact(root,report,prior=None):
    doc = read(root/"workflow.json")
    require(doc==workflow(report),"stale work order")
    hashes = read(root/"receipt.json")["files"]
    info = dict(status="HOLD",state=report["state"],revision=report["revision"],next=doc["next"],
                issues=report["findings"],selected=report.get("selected"),editable=report["editable"])
    if report.get("options"):
        info["options"] = report["options"]
    if prior:
        old = read(prior/"receipt.json")["files"]
        info["changed"] = sorted(k for k in hashes.keys()|old.keys() if hashes.get(k)!=old.get(k))
    return dict(context=info,context_utf8_bytes=len(canonical(info)),
                files_bytes=sum((root/k).stat().st_size for k in hashes))
