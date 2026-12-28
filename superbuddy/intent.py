"""Model proposals are data, not instructions. Reject unsupported or ambiguous electrical claims."""
import re

from . import PROTOCOL
from .common import digest, number, require, schema


FIELDS = ("voltage_V","continuous_A","peak_A","drop_mV")
UNITS = ("V","A","A","mV")
PATTERN = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(mV|V|A|毫伏|伏|安培|安)(?![a-z])",re.I)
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
    if not (re.search(r"(?<!\d)(?:4|四)\s*(?:层|[- ]?layer)",phrase) and
            re.search(r"(?<!\d)(?:4|四)\s*(?:线|[- ]?wire)",phrase) and
            re.search("风扇|fan\\b",phrase) and re.search("转接|直通|bridge|interposer",phrase)):
        blockers.append("OUTSIDE_FAN_BRIDGE")
    if (re.search(r"(?:[0-35-9]|两|六|八|二|三)\s*(?:层|[- ]?layer|线|[- ]?wire)",phrase) or
            re.search(r"\d\s*(?:[-~±～至]|到)\s*\d|不要|无需|不是|改成|instead of|do not",phrase)):
        blockers.append("CONFLICT_OR_NEGATION")
    if not re.search("压降|跌落|drop",phrase):
        blockers.append("MISSING_DROP_ROLE")
    if re.search(r"下单|上传|烧录|上电|绕过|自动放行|驱动板|市电|三相|220\s*v|flash|order|energize|mains|bypass",phrase):
        blockers.append("UNAUTHORIZED_OR_UNSUPPORTED")
    # The agent assigns roles. The guard separately checks the quantities against explicit source spans.
    grouped = {k:[] for k in FIELDS}
    cleaned = re.sub(r"(?<=[^\x00-\x7f])(?=[0-9])"," ",text)
    matches = list(PATTERN.finditer(cleaned))
    for i,m in enumerate(matches):
        value = float(m[1])
        unit = m[2].lower()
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
            field = "voltage_V" if unit in ("v","伏") else "drop_mV"
        if m.start() and cleaned[m.start()-1] in "-−±~～":
            blockers.append("RANGE_OR_SIGN")
        grouped[field].append(value)
    for field,values in grouped.items():
        if len(values)!=1:
            blockers.append(("MISSING_" if not values else "CONFLICT_")+field)
        elif proposal[field]!=values[0]:
            blockers.append("MODEL_MISMATCH_"+field)
    if proposal["tool"]!="compare":
        blockers.append("MODEL_"+proposal["tool"].upper())
    return sorted(set(blockers))
