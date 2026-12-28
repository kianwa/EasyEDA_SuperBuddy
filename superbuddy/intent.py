"""Model proposals are data, not instructions. Reject unsupported or ambiguous electrical claims."""
import re

from . import PROTOCOL
from .common import digest, number, require, schema


FIELDS = ("voltage_V","continuous_A","peak_A","drop_mV")
PATTERN = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(mV|mA|VDC|V|A|毫伏|毫安|伏|安培|安)(?![a-z])",re.I)
NEGATION = re.compile("不要|无需|不用|不是|改成|instead of|do not|don't")
DESIGN = re.compile(r"\d|层|线|风扇|转接|直通|压降|电流|峰值|电压|铜|孔|layer|wire|fan|bridge|drop|current|peak|volt")
CLAUSE = re.compile(r"[,，、。；;！!？?]|\.(?!\d)")
DROP = re.compile(r"压降|跌落|\bdrop\b")
LOOP = re.compile(r"总|供回|回路|往返|合计|来回|\b(?:total|loop|round[ -]trip)\b")
ONE_WAY = re.compile(r"单程|单向|单根|单边|仅供电|仅回流|one[ -]way|single[ -]rail")
OTHER_VOLTAGE = re.compile(r"纹波|噪声|阈值|采样|逻辑电平|信号电压|上拉|ripple|noise|threshold|pull[- ]?up|logic level")
CURRENT = re.compile("峰|启动|额定|持续|连续|运行|peak|startup|rated|continuous|steady")
OTHER_CURRENT = re.compile(r"电源|适配器|端子|保险丝|限流|接插件|连接器|供电能力|\b(?:supply|adapter|fuse|connector|limit)\b")
EXTRA_CIRCUIT = re.compile(
    r"(?:双|多|[二两三四五六七八九]|[2-9]|\d{2,})\s*(?:路|个|台|只)\s*风扇|风扇\s*[x×]\s*[2-9]|"
    r"(?:加|带|装|集成|需要)[^,，、。；;]{0,6}(?:保险丝|熔断器|保护电路|检测电路|继电器|功率管|开关管)|"
    r"\b(?:two|dual|multiple|[2-9]\d*)[ -](?:channel[ -])?fans?\b|\b(?:add|include|with) (?:a )?(?:fuse|relay)\b")
TOOLS = ("compare","clarify","scope")


def brief(text):
    require(type(text) is str and 1<=len(text.strip())<=1800 and all(ord(c)>=32 for c in text),"one plain sentence required")
    return dict(protocol=PROTOCOL,request_sha256=digest(text.encode()),input=text,
                tools=list(TOOLS),proposal={"tool":"compare|clarify|scope",**dict.fromkeys(FIELDS)},
                rules="V, rated A, startup peak A, total loop mV. Missing/conflict = null. Four-layer 4-wire fan bridge only. No commands.")


def guard(text,proposal):
    brief(text)
    schema(proposal,"tool "+" ".join(FIELDS))
    require(proposal["tool"] in TOOLS,"unsupported model tool")
    for k in FIELDS:
        if proposal[k] is not None:
            number(proposal[k],0,10**6)
    phrase = text.lower()
    blockers = []
    four = lambda unit: re.search(r"(?<![\d.十百千万])(?:4|四)\s*(?:" + unit + ")",phrase)
    if not (re.search(r"风扇|\bfan\b",phrase) and re.search("转接|直通|bridge|interposer",phrase)):
        blockers.append("OUTSIDE_FAN_BRIDGE")
    else:
        # The only board this release builds. Say so and ask, rather than assume or call it out of scope.
        blockers += [code for code,unit in (("UNCONFIRMED_FOUR_LAYER","层|[- ]?layer"),("UNCONFIRMED_FOUR_WIRE","线|[- ]?wire"))
                     if not four(unit)]
    # A negation only matters in a clause that talks about the design: "我不是很懂电路" is not a constraint.
    negated = any(NEGATION.search(c) and DESIGN.search(c) for c in CLAUSE.split(phrase))
    if (re.search(r"(?:\d{2,}|[0-35-9一二两三五六七八九十]|十四)\s*(?:层|[- ]?layer|线|[- ]?wire)",phrase) or
            re.search(r"±|\+/-|\d\s*(?:[-~～至到–—]|\bto\b)\s*\d",phrase) or negated):
        blockers.append("CONFLICT_OR_NEGATION")
    if not DROP.search(phrase):
        blockers.append("MISSING_DROP_ROLE")
    if EXTRA_CIRCUIT.search(phrase) or re.search(
                 r"交流|交变|电机驱动|升压|降压|充电|隔离电源|车规|救生|生命支持|限流器|气囊|"
                 r"板载|板上(?:要|带|加|有|集成)|内置|集成(?:保护|主控|控制器)|单片机|(?<!外部)(?<!外接)主控|"
                 r"(?<!外部)(?<!外接)(?<!external )(?<![a-z])(?:mcu|stm32|esp32)|"
                 r"\bac\b|vac\b|on[- ]?board|three[- ]phase|motor driver|inverter|convert(?:er)?|buck|boost|airbag|battery charger",phrase):
        blockers.append("OUTSIDE_PASSIVE_BRIDGE")
    # Numeric timing and board constraints cannot be expressed in the four-field proposal.
    if re.search(r"\d\s*(?:[kmg]?hz|赫兹|千赫|转/分|rpm|mm|mil|厘米|毫米|[mμu]?s\b|秒|毫秒|°c|℃|[kμm]?ω)",phrase):
        blockers.append("UNSUPPORTED_CONSTRAINT")
    # Describing inrush or saying "in order to" does not ask the tool to take action.
    if re.search(r"下单|上传|烧录|上电(?!瞬间|时|峰值|电流|浪涌)|绕过|自动放行|驱动板|市电|三相|220\s*v|"
                 r"\bflash\b|(?<!in )\border\b|\benergi[sz]e\b|\bmains\b|\bbypass\b|\bupload\b|\bpower (?:it )?on\b",phrase):
        blockers.append("UNAUTHORIZED_OR_UNSUPPORTED")
    # The agent assigns roles. The guard separately checks the quantities against explicit source spans.
    grouped = {k:[] for k in FIELDS}
    cleaned = re.sub(r"(?<=[^\x00-\x7f])(?=[0-9])"," ",text)
    cleaned = re.sub(r"(?i)(?<![a-z])dc\s*(?=\d)"," ",cleaned)   # nameplate style: DC12V
    matches = list(PATTERN.finditer(cleaned))
    for i,m in enumerate(matches):
        value = float(m[1])
        unit = m[2].lower()
        before = cleaned[matches[i-1].end() if i else 0:m.start()].lower()
        after = cleaned[m.end():matches[i+1].start() if i+1<len(matches) else None].lower()
        left,right = CLAUSE.split(before)[-1],CLAUSE.split(after)[0]
        if unit in ("ma","毫安"):
            value,unit = value/1000,"a"
        if unit in ("a","安","安培"):
            mode = left if CURRENT.search(left) else right
            peak = re.search("峰|启动|peak|startup",mode)
            rated = re.search("额定|持续|连续|运行|rated|continuous|steady",mode)
            if bool(peak)==bool(rated) or OTHER_CURRENT.search(left+" "+right):
                blockers.append("AMBIGUOUS_CURRENT_ROLE")
                continue
            if (re.search(r"以上|以下|左右|至少|不低于|大于|小于|[<>≥≤]|\bat least\b|\bor more\b",left+" "+right)
                    or re.search(r"\d\s*(?:或|/|\bor\b)\s*$",left)):
                blockers.append("RANGE_OR_SIGN")
            field = "peak_A" if peak else "continuous_A"
        else:
            field = "voltage_V" if unit in ("v","vdc","伏") else "drop_mV"
            if field=="drop_mV":
                # A per-conductor limit is not the budget for both rails and all four contacts.
                role = left+" "+right
                if not (DROP.search(role) and LOOP.search(role)) or ONE_WAY.search(role):
                    blockers.append("MISSING_DROP_ROLE")
            if OTHER_VOLTAGE.search(left+" "+right) or (field=="voltage_V" and DROP.search(left)):
                blockers.append("AMBIGUOUS_VOLTAGE_ROLE")
        if re.search(r"[-−±~～]\s*$",cleaned[:m.start()]):
            blockers.append("RANGE_OR_SIGN")
        grouped[field].append(value)
    for field,values in grouped.items():
        if len(values)!=1:
            blockers.append(("MISSING_" if not values else "CONFLICT_")+field)
        elif proposal[field]!=values[0]:
            blockers.append("MODEL_MISMATCH_"+field)
    if not blockers:
        if (not 0.01<=proposal["continuous_A"]<=100 or
                not proposal["continuous_A"]<=proposal["peak_A"]<=150 or
                not 1<=proposal["voltage_V"]<=48 or
                not 0.1<=proposal["drop_mV"]<=2000 or
                proposal["drop_mV"]>=proposal["voltage_V"]*1000):
            blockers.append("OUTSIDE_SCREEN_OR_REVERSED_RATINGS")
    if proposal["tool"]!="compare":
        blockers.append("MODEL_"+proposal["tool"].upper())
    return sorted(set(blockers))


def reconcile(text,proposals):
    require(proposals,"no model proposals")
    for p in proposals:
        guard(text,p)
    conflicts = [k for k in ("tool",*FIELDS) if any(p[k]!=proposals[0][k] for p in proposals[1:])]
    # A disagreement never chooses a winner or treats one model's numbers as the missing answer.
    if conflicts:
        return dict(proposals[0],tool="clarify",**{k:None for k in conflicts if k in FIELDS}),conflicts
    return proposals[0],[]
