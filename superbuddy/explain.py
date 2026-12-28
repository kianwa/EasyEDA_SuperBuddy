"""Plain-language wording for every state and finding. Presentation only: no gate reads these strings."""
from .intent import FIELDS


FIELD = dict(zip(FIELDS,("供电电压","持续电流","启动峰值电流","允许的供回路总压降")))
UNIT = dict(zip(FIELDS,("V","A","A","mV")))
ASK = dict(zip(FIELDS,(
    "写明供电电压，例如“12 V”。",
    "写明持续（额定）电流，查风扇铭牌或手册。",
    "查风扇手册的启动电流（starting / inrush current），或用电流探头实测。不要用额定电流代替。",
    "写明峰值下板与四个接点的供回总压降预算。用电源最低输出电压减去风扇最低工作电压，再扣除板外线束等压降，避免重复扣接点。")))
STATE = {
    "candidate":("可以继续复核的候选","在三档铜路径里选出了一档各项都有余量的，并生成了候选工程。它还不能送厂。"),
    "rejected":("已拒绝：电流路径不够","三档铜路径都没有正余量，所以没有生成工程。"),
    "clarify":("先补数据，再继续","原话里缺少或说不清会改变结论的数据，所以没有生成工程。"),
    "scope":("超出本版自动范围","这不是本版能自动出工程的板型或动作，只给出分阶段工作单。"),
}
NEXT = {
    "candidate":"在嘉立创 EDA 专业版里打开 candidate/ 的副本，按复核单逐项补证据。",
    "plan":"这次只有计划。准备好 Node 26+ 和构建器后去掉 --plan-only 重跑，再生成可编辑工程。",
    "rejected":"先核负载、电源和端子手册，再评估更宽铜或更低接触电阻的方案。不要靠改限值通过。",
    "clarify":"把缺的那一项补进原话，在新目录重跑。",
    "scope":"按 workflow.json 的十个阶段，配合其他已审核的技能逐步做。本版不会为它生成工程。",
}
CODES = {
    "OUTSIDE_FAN_BRIDGE":("不是四层四线风扇转接板","本版只会自动生成“四层、四线风扇直通转接板”。",
                          "换成支持的板型，或按工作单分阶段做。"),
    "OUTSIDE_PASSIVE_BRIDGE":("超出低压直流直通板范围","本版只接一台风扇，四根线直通，不含板载主控、功率变换、保险丝、驱动或保护电路。",
                              "这些功能要单独选型、核对手册并设计保护，本版不会代做。"),
    "UNSUPPORTED_CONSTRAINT":("有本版不能自动落实的约束","本版不能从原话自动改动频率、时序、机械尺寸、铜温或接触电阻等档案条件。",
                              "保留原始约束，先按工作单核对档案和板型。不要用示例参数代替。"),
    "UNAUTHORIZED_OR_UNSUPPORTED":("含不代做的动作或高风险类别","下单、上传、烧录、上电、绕过保护不会代做。市电、三相和驱动板不在支持范围内。",
                                   "去掉这些要求。需要时由你本人在确认证据后操作。"),
    "UNCONFIRMED_FOUR_LAYER":("没说板子几层","本版只生成四层板：供电和回流各用三层铜并联。",
                              "确认可以用四层板，并在原话里写上“四层”。"),
    "UNCONFIRMED_FOUR_WIRE":("没说风扇是几线","本版只支持四线风扇：电源、地、测速和调速。",
                             "确认风扇是四线接口，并在原话里写上“四线”。两线、三线风扇本版不支持。"),
    "CONFLICT_OR_NEGATION":("有范围、否定或互相矛盾的说法","例如“5 到 12 V”“不要四层”，无法确定唯一的设计目标。",
                            "每个量只给一个确定的数，去掉否定和二选一。"),
    "MISSING_DROP_ROLE":("缺少明确的总压降预算","请在同一分句中写明“供回总压降”和 mV 数值，单根导线的压降不等于完整回路预算。",ASK["drop_mV"]),
    "AMBIGUOUS_VOLTAGE_ROLE":("无法确认供电或压降","纹波、阈值和信号电平不能当成供电电压或供回总压降。",
                              "分别写清直流供电电压和峰值下允许的供回总压降。"),
    "AMBIGUOUS_CURRENT_ROLE":("无法确认风扇的持续或峰值电流","电源和端子的额定电流不能代替负载电流。",
                              "分别写明风扇的持续电流和启动峰值，电源额定值另列。"),
    "RANGE_OR_SIGN":("数值带范围或正负号","下限、近似值和带符号的范围不能当成确定的目标。","请确认最坏工况对应的设计值和单位。"),
    "OUTSIDE_SCREEN_OR_REVERSED_RATINGS":("数值超出筛选范围或大小关系不对",
                                          "本版只筛选 1–48 V、持续 0.01–100 A、峰值不小于持续且不超过 150 A、压降 0.1–2000 mV。",
                                          "核对单位和数值，例如峰值不应小于持续电流。"),
    "MODEL_CLARIFY":("AI 认为信息不够","模型主动选择了先澄清。","按列出的缺项补充后重跑。"),
    "MODEL_SCOPE":("AI 判断不是风扇转接板","模型认为这个需求不在支持范围内。",
                   "确认板型。若确实是转接板，把“四层、四线、风扇、转接”写清楚。"),
    "drop_mV":("压降超出预算","按最坏情况（热铜、每排坏一个孔、四个接点）算，峰值电流下的供回路压降达到或超过预算。",
               "在满足负载电压要求的前提下，评估更宽的铜或接触电阻更低的端子。"),
    "loss_W":("板上发热超出设定上限","持续电流下铜和接点的损耗达到档案里的上限。",
              "降低电流或回路电阻。上限是档案里的假设，要用实测温升确认。"),
    "via_A":("单个过孔电流超限","假设每排坏一个孔并计入不均流后，最忙的过孔超过了每孔峰值上限。",
             "增加孔数或换更宽的一档。每孔上限是档案假设，要用板厂的孔铜数据确认。"),
    "terminal_A":("持续电流超过端子额定","接点的持续电流额定值不够，加宽铜也解决不了。",
                  "换额定更高的端子或并联接点，更新档案后重算。"),
    "peak_terminal_A":("峰值电流超过端子峰值能力","接点的短时电流能力不够。",
                       "核对端子手册的峰值或浪涌数据，或降低启动电流。"),
    "LOGICAL_STACK_NOT_PHYSICAL":("缺少完整物理叠层","方案采用 1/15/16/2 四个逻辑铜层，当前生成器只写出顶、底两层的铜厚记录。",
                                  "在客户端的层管理器里确认四层叠层、铜厚和介质厚度，再按实际值重算。"),
    "REFERENCE_PLANE_NOT_FILLED":("没有参考地铺铜","离线生成器不铺铜（D006），两条信号线下方缺完整的地参考面。",
                                  "在客户端给 PGND 铺铜并重建，回读确认无孤岛、无跨缝，再跑原生 DRC。"),
    "SYNTHETIC_LANDS_ONLY":("端子是示意焊线盘，不是真实料号","两端各只有 4 个合成焊盘，没有接插件型号、封装或额定值依据。",
                            "选定真实端子，按手册核对封装、额定电流和接触电阻，更新档案后重跑。"),
    "INDEPENDENT_PROTECTION_REQUIRED":("板上没有独立保护和关断","转接板不含保险、限流或开关。PWM 高阻时风扇可能全速。",
                                       "在外部电源侧配置独立保护与物理切断，并由合格人员评审。"),
    "CONFIRM_EXTERNAL_CONTROLLER":("外部控制器尚未确认","PWM、TACH 的电平、上拉和定时器资源来自示例档案，不是你的控制器。",
                                   "按 firmware/interface.json 的待确认项逐条核对控制器手册。"),
    "NATIVE_ERC_DRC_NOT_RUN":("没在嘉立创 EDA 里跑过原生检查","离线核对不能代替客户端的 ERC 和 DRC。",
                              "用专业版打开工程副本，保存并重载后运行原生 ERC 和 DRC。"),
    "PCB_DFM_NOT_RUN":("没做 PCB 可制造性检查","线宽、孔径、环宽和板边间距未经板厂工艺核对。",
                       "导出同一版本的制造文件，在嘉立创 DFM 里检查并保留报告。"),
    "SMT_DFM_NOT_RUN":("没做贴片装配检查","BOM、坐标、极性和钢网未核对。本例只有焊线盘。",
                       "需要贴装时，按同一版本导出 BOM 和坐标后做 SMT DFM。"),
    "BENCH_NOT_RUN":("没有任何实物测量","只估算了压降和损耗，没有计算温升，也没有验证故障响应。",
                     "首件先做无源检查，再由合格人员在限流电源下测四线压降和温升。"),
}
FIRST = ("OUTSIDE_FAN_BRIDGE","OUTSIDE_PASSIVE_BRIDGE","UNAUTHORIZED_OR_UNSUPPORTED","UNSUPPORTED_CONSTRAINT","MODEL_SCOPE")


def explain(code):
    """Return (title, meaning, action). Unknown codes are a programming error, not a silent pass."""
    for prefix,title,meaning,action in (
            ("MISSING_","缺少{}","原话里找不到这一项，不能替你猜。",None),
            ("CONFLICT_","{}出现了不止一个值","同一个量有多个数，无法确定用哪个。","只保留一个确定值。"),
            ("MODEL_MISMATCH_","AI 读到的{}与原话不一致","模型提案里的数和原话里的数不同，已按原话拦截。","不用改需求，直接重跑；原话有歧义时请改写。")):
        field = code[len(prefix):]
        if code.startswith(prefix) and field in FIELD:
            return title.format(FIELD[field]),meaning,action or ASK[field]
    return CODES[code]


def ordered(state,findings):
    return sorted(findings,key=lambda c:(c not in FIRST,c.startswith("MODEL_"))) if state=="scope" else list(findings)


def step(report):
    return NEXT["plan" if report["state"]=="candidate" and not report["editable"] else report["state"]]


def goal(proposal):
    return " · ".join(f"{FIELD[k]} {proposal[k]:g} {UNIT[k]}" if proposal[k] is not None else f"{FIELD[k]} 未给出"
                      for k in FIELDS)


def review(text,proposal,report,power,eco=None):
    state = report["state"]
    title,meaning = STATE[state]
    if state=="candidate" and not report["editable"]:
        title,meaning = "只有方案，尚未建板","已完成供回路初筛，只有计划与固件接口草案。没有生成可编辑工程，也没有回读图纸。"
    rows = ["# 复核单 · "+title,"",
            "> HOLD：这是给人复核的工程辅助结果，不是制造、采购或安全放行。","",
            "**你的原话**","","    "+text,"","**提案值（未经确认）**："+goal(proposal),"","## 结论","",meaning]
    if report.get("model_conflicts"):
        rows += ["","模型对以下字段有分歧，已停止生成："+"、".join(FIELD.get(k,"工具选择") for k in report["model_conflicts"])+"。"]
    if power:
        rows += ["","## 三档铜路径（最坏情况）","","|档位|铜宽|每排孔数|峰值压降|结论|","|---|---:|---:|---:|---|"]
        for c in power["candidates"]:
            verdict = ("选中" if c["option"]==power["selected"] else "可用") if not c["findings"] else \
                      "不通过："+"、".join(explain(k)[0] for k in c["findings"])
            rows.append(f"|{c['option']}|{c['width_mil']} mil|{c['vias_per_bank']}|{c['drop_mV']:.2f} mV|{verdict}|")
    if eco:
        show = lambda v:"未给出" if v is None else v if isinstance(v,str) else f"{v:g}"
        moved = "、".join(f"{FIELD.get(k,k)} {show(a)} → {show(b)} {UNIT.get(k,str())}".strip() for k,(a,b) in sorted(eco["goals"].items()))
        rows += ["","## 相对上一版","",f"目标变化：{moved or '无'}。"+
                 (f"档位 {eco['old_option']} → {eco['new_option']}。器件位置、原理图连接和脚表未变，铜宽和孔阵按新目标重算。"
                  if state=="candidate" else "新目标没有通过筛选，上一版保持原样。")]
    codes = ordered(state,report["findings"])
    rows += ["",f"## 还差什么（{len(codes)} 项）",""]
    for i,code in enumerate(codes,1):
        name,why,todo = explain(code)
        rows.append(f"{i}. **{name}**（`{code}`）：{why}**要做的事：**{todo}")
    rows += ["","## 下一步","",step(report)]
    if state=="candidate":
        rows += ["",
                 "1. 核真实线束、端子、孔铜、电源与独立关断。确认人工位置、参考面、供回铜及机械间隙。",
                 "2. 原生图面、逐脚、重铺、保存重载、ERC 和 DRC 分项回读。变更后重算并冻结新版。",
                 "3. 核同版 Gerber、钻孔、阻焊、钢网、BOM 与坐标。嘉立创 PCB 与 SMT DFM 分开留证。",
                 "4. 由合格人员评审保护和限能台架，先做无源检查与首件测量。不得自动驱动负载。"]
    rows += ["","## 图","","- `preview/summary.svg`：结论卡。"]
    if power:
        rows.append("- `preview/power.svg`：三档压降与各项余量。")
    if state=="candidate":
        rows.append("- `preview/board.svg`：四个铜层分别走了什么。")
    return "\n".join(rows)+"\n"
