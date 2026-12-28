"""Model proposals are data, not instructions. Reject unsupported or ambiguous electrical claims."""
import re

from . import PROTOCOL
from .common import digest, number, require, schema


FIELDS = ("voltage_V","continuous_A","peak_A","drop_mV")
PATTERN = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(mV|mA|VDC|V|A|毫伏|毫安|伏|安培|安)(?![a-z])",re.I)
NEGATION = re.compile("不要|无需|不用|不是|改成|instead of|do not|don't")
DESIGN = re.compile(r"\d|层|线|风扇|转接|直通|压降|电流|峰值|电压|铜|孔|layer|wire|fan|bridge|drop|current|peak|volt")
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
    four = lambda unit: re.search(r"(?<!\d)(?:4|四)\s*(?:" + unit + ")",phrase)
    if not (re.search("风扇|fan\\b",phrase) and re.search("转接|直通|bridge|interposer",phrase)):
        blockers.append("OUTSIDE_FAN_BRIDGE")
    else:
        # The only board this release builds. Say so and ask, rather than assume or call it out of scope.
        blockers += [code for code,unit in (("UNCONFIRMED_FOUR_LAYER","层|[- ]?layer"),("UNCONFIRMED_FOUR_WIRE","线|[- ]?wire"))
                     if not four(unit)]
    # A negation only matters in a clause that talks about the design: "我不是很懂电路" is not a constraint.
    negated = any(NEGATION.search(c) and DESIGN.search(c) for c in re.split(r"[,，。；;.!！?？]",phrase))
    if (re.search(r"(?:[0-35-9]|两|六|八|二|三)\s*(?:层|[- ]?layer|线|[- ]?wire)",phrase) or
            re.search(r"\d\s*(?:[-~±～至]|到)\s*\d",phrase) or negated):
        blockers.append("CONFLICT_OR_NEGATION")
    if not re.search("压降|跌落|drop",phrase):
        blockers.append("MISSING_DROP_ROLE")
    if re.search(r"(?:交流|交变|电机驱动|升压|降压|充电|隔离电源|车规|救生|生命支持|限流器|气囊|"
                 r"motor driver|inverter|convert(?:er)?|buck|boost|airbag|battery charger)",phrase):
        blockers.append("OUTSIDE_PASSIVE_BRIDGE")
    # A bare "上电" or "in order to" describes the load, not a request to act.
    if re.search(r"下单|上传|烧录|(?:自动|帮我|替我|代我|直接)上电|上电(?:测试|验证|试)|绕过|自动放行|驱动板|市电|三相|220\s*v|"
                 r"\bflash\b|(?<!in )\border\b|\benergi[sz]e\b|\bmains\b|\bbypass\b",phrase):
        blockers.append("UNAUTHORIZED_OR_UNSUPPORTED")
    # The agent assigns roles. The guard separately checks the quantities against explicit source spans.
    grouped = {k:[] for k in FIELDS}
    cleaned = re.sub(r"(?<=[^\x00-\x7f])(?=[0-9])"," ",text)
    cleaned = re.sub(r"(?i)(?<![a-z])dc\s*(?=\d)"," ",cleaned)   # nameplate style: DC12V
    matches = list(PATTERN.finditer(cleaned))
    for i,m in enumerate(matches):
        value = float(m[1])
        unit = m[2].lower()
        if unit in ("ma","毫安"):
            value,unit = value/1000,"a"
        if unit in ("a","安","安培"):
            before = cleaned[matches[i-1].end() if i else 0:m.start()].lower()
            after = cleaned[m.end():matches[i+1].start() if i+1<len(matches) else None].lower()
            left = re.split(r"[,，、;；]",before)[-1]
            right = re.split(r"[,，、;；]",after)[0]
            mode = left if re.search("峰|启动|额定|持续|连续|运行|peak|startup|rated|continuous|steady",left) else right
            peak = re.search("峰|启动|peak|startup",mode)
            rated = re.search("额定|持续|连续|运行|rated|continuous|steady",mode)
            if bool(peak)==bool(rated):
                blockers.append("AMBIGUOUS_CURRENT_ROLE")
                continue
            field = "peak_A" if peak else "continuous_A"
        else:
            field = "voltage_V" if unit in ("v","vdc","伏") else "drop_mV"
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
