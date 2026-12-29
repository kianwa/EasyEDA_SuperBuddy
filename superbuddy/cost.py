"""Compare declared, same-scope builds. Arithmetic is exact in millionths of one currency."""
from datetime import date
import re

from .common import canonical, digest, require, schema


FEES = "pcb setup assembly test rework freight tax engineering"
GATES = "function safety electrical mechanical production supply"
PROTOCOL = "superbuddy/cost/1"
SCALE = 1_000_000


def text(s):
    require(isinstance(s,str) and s.strip()==s and 0<len(s)<=500 and s.isprintable(),"invalid cost label or basis")
    return s


def qty(n,minimum=1,maximum=10**9):
    require(type(n) is int and minimum<=n<=maximum,"invalid quantity or basis points")
    return n


def amount(s):
    require(isinstance(s,str) and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,6})?",s),
            "use nonnegative decimal strings with up to six places or null for unknown")
    whole,_,fraction = s.partition(".")
    return int(whole)*SCALE+int(fraction.ljust(6,"0"))


def money(n):
    return f"{n//SCALE}.{n%SCALE:06d}".rstrip("0").rstrip(".")


def ceiling(n,d):
    return (n+d-1)//d


def day(s):
    require(isinstance(s,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",s),"expected ISO date")
    return date.fromisoformat(s)


def calculate(option,need,on,limits,mode):
    schema(option,"id revision source priced valid_until gates built yield_bp fees bom")
    name = text(option["id"])
    text(option["revision"])
    text(option["source"])
    issues = []
    priced = day(option["priced"])
    require(priced<=on,"future price")
    if option["valid_until"] is not None:
        expiry = day(option["valid_until"])
        require(expiry>=priced,"invalid price interval")
        if expiry<on:
            issues.append("EXPIRED")
    elif mode=="quote":
        issues.append("VALIDITY_UNKNOWN")
    gates = schema(option["gates"],GATES)
    for k in GATES.split():
        state = gates[k]
        require(state in ("pass","fail","unknown"),"bad engineering gate")
        if state!="pass":
            issues.append(k+":"+state)
    built = qty(option["built"])
    good = None
    if option["yield_bp"] is None:
        issues.append("YIELD_UNKNOWN")
    else:
        good = built*qty(option["yield_bp"],0,10000)//10000
        if good<need:
            issues.append("INSUFFICIENT_GOOD")
    fees = schema(option["fees"],FEES)
    costs,missing,buys = {},[],{}
    for key in FEES.split():
        if fees[key] is None:
            missing.append(key)
        else:
            costs[key] = amount(fees[key])
    parts = option["bom"]
    require(isinstance(parts,list) and 1<=len(parts)<=5000,"need an explicit populated BOM")
    material = 0
    for part in parts:
        schema(part,"sku each extra moq multiple unit")
        sku = text(part["sku"])
        require(sku not in buys,"aggregate the same purchasing item first")
        fitted = built*qty(part["each"])
        step = qty(part["multiple"])
        buy = ceiling(max(fitted+qty(part["extra"],0),qty(part["moq"])),step)*step
        charge = None
        if part["unit"] is None:
            missing.append("unit:"+sku)
        else:
            charge = amount(part["unit"])*buy
            material += charge
        buys[sku] = dict(fitted=fitted,buy=buy,excess=buy-fitted,charge=money(charge) if charge is not None else None)
    costs["known_parts"] = material
    known = sum(costs.values())
    if missing:
        issues.append("PRICE_INCOMPLETE")
    # A partial sum can already disprove compliance, but can never establish it.
    for key,limit in limits.items():
        if limit is not None and known>amount(limit)*(need if key=="per_good" else 1):
            issues.append("OVER_"+key.upper())
    total = None if missing else known
    return dict(id=name,revision=option["revision"],source=option["source"],priced=option["priced"],
                valid_until=option["valid_until"],built=built,estimated_good=good,
                breakdown={k:money(v) for k,v in costs.items()},purchases=buys,
                known_subtotal=money(known),missing=missing,issues=issues,
                batch=money(total) if total is not None else None,
                per_required_good=money(ceiling(total,need)) if total is not None and good and good>=need else None),total


def compare(data):
    schema(data,"protocol basis currency as_of mode required_good limits options")
    require(data["protocol"]==PROTOCOL and data["mode"] in ("estimate","quote"),"invalid cost format")
    require(re.fullmatch("[A-Z]{3}",text(data["currency"])),"one currency code required")
    text(data["basis"])
    need,on = qty(data["required_good"]),day(data["as_of"])
    limits = schema(data["limits"],"batch per_good")
    opts = data["options"]
    require(isinstance(opts,list) and 1<=len(opts)<=32,"need 1 to 32 comparable options")
    results = [calculate(o,need,on,limits,data["mode"]) for o in opts]
    rows = [r for r,_ in results]
    require(len({r["id"] for r in rows})==len(rows),"duplicate cost option")
    eligible = {r["id"]:total for r,total in results if not r["issues"]}
    least = min(eligible.values(),default=None)
    best = [key for key,total in eligible.items() if total==least]
    return dict(status="HOLD",protocol=PROTOCOL,input_sha256=digest(canonical(data)),as_of=data["as_of"],
                basis=data["basis"],currency=data["currency"],mode=data["mode"],required_good=need,limits=limits,
                options=rows,eligible=len(eligible),lowest_eligible=best if len(eligible)>=2 else [],
                findings=[] if eligible else ["NO_ELIGIBLE_BUILD"],write_authority="none",release="blocked")
