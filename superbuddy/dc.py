"""DC budget of two series paths. Each foil section has explicit parallel endpoints."""
import math

from .common import canonical, digest, number, require, schema


def label(value):
    require(isinstance(value,str) and 0<len(value)<=80 and value==value.strip() and value.isprintable(),
            "invalid section, net or layer name")
    return value


def section(item,rho,peak,continuous):
    kind = item["kind"]
    out = dict(name=label(item["name"]),kind=kind,findings=[])
    if kind=="foil":
        schema(item,"kind name parallel")
        paths = item["parallel"]
        require(isinstance(paths,list) and 1<=len(paths)<=64,"explicit parallel strips required")
        resistance = {}
        for p in paths:
            schema(p,"layer length_mm width_mm copper_um")
            layer = label(p["layer"])
            require(layer not in resistance,"duplicate parallel layer")
            resistance[layer] = rho*number(p["length_mm"],.001,10000)/(
                number(p["width_mm"],.001,1000)*number(p["copper_um"],1,1000))
        nominal = degraded = 1/math.fsum(1/r for r in resistance.values())
        out["layer_peak_A"] = {k:peak*nominal/r for k,r in resistance.items()}
        require(math.isclose(math.fsum(out["layer_peak_A"].values()),peak),"parallel current imbalance")
    elif kind=="via":
        schema(item,"kind name count span_mm finished_hole_mm plating_um imbalance limit_peak_A")
        count = item["count"]
        require(type(count) is int and 1<=count<=10000,"invalid via count")
        plating = number(item["plating_um"],1,200)
        area = math.pi*(number(item["finished_hole_mm"],.01,10)+plating/1000)*plating
        single = rho*number(item["span_mm"],.001,20)/area
        nominal = single/count
        degraded = single/(count-1) if count>1 else None
        limit = number(item["limit_peak_A"],.001,1000)
        factor = number(item["imbalance"],1,100)
        out["max_via_peak_A"] = min(peak,peak*factor/max(1,count-1))
        if count==1:
            out["findings"].append("OPEN_CIRCUIT")
        if out["max_via_peak_A"]>=limit:
            out["findings"].append("VIA_PEAK_LIMIT")
    else:
        require(kind=="contact","unknown DC section")
        schema(item,"kind name resistance_mohm limit_A limit_peak_A")
        nominal = degraded = number(item["resistance_mohm"],.00001,10000)
        limit = number(item["limit_A"],.001,10000)
        peak_limit = number(item["limit_peak_A"],limit,10000)
        if continuous>=limit or peak>=peak_limit:
            out["findings"].append("CONTACT_LIMIT")
    return dict(out,nominal_mohm=nominal,one_open_mohm=degraded)


def screen(data):
    schema(data,"basis continuous_A peak_A max_drop_mV max_loss_W copper_C supply return")
    require(type(data["basis"]) is str and 0<len(data["basis"].strip())<=500,"document assumptions and omissions")
    continuous = number(data["continuous_A"],.001,10000)
    peak = number(data["peak_A"],continuous,10000)
    drop = number(data["max_drop_mV"],.001,1e6)
    loss = number(data["max_loss_W"],.000001,1e6)
    rho = 17.24*(1+.00393*(number(data["copper_C"],20,180)-20))
    rails,findings = {},[]
    for role in ("supply","return"):
        leg = schema(data[role],"net series")
        series = leg["series"]
        net = label(leg["net"])
        require(isinstance(series,list) and 1<=len(series)<=100 and net not in rails,
                "two distinct nonempty supply and return paths required")
        rows = [section(x,rho,peak,continuous) for x in series]
        require(len({r["name"] for r in rows})==len(rows) and any(r["kind"]=="foil" for r in rows),
                "need uniquely named sections and copper on each path")
        rails[net] = rows
        findings.extend(f'{net}/{r["name"]}: {k}' for r in rows for k in r["findings"])
    parts = [row for path in rails.values() for row in path]

    def total(field):
        if any(p[field] is None for p in parts):
            return None
        # Receipts compare exact values; built-in float sum changed in Python 3.12.
        resistance = math.fsum(p[field] for p in parts)
        return dict(loop_mohm=resistance,drop_mV=resistance*peak,loss_W=resistance*continuous**2/1000)

    nominal,worst = total("nominal_mohm"),total("one_open_mohm")
    test = worst or nominal
    if test["drop_mV"]>=drop:
        findings.append("LOOP_DROP_LIMIT")
    if test["loss_W"]>=loss:
        findings.append("LOOP_LOSS_LIMIT")
    return dict(status="HOLD",input_sha256=digest(canonical(data)),basis=data["basis"],rails=rails,
                nominal=nominal,one_open_per_bank=worst,findings=findings,
                scope="declared DC sections only; one open per bank, no current rating, temperature rise or protection proof")
