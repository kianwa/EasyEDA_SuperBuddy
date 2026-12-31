"""Read-only, scoped observations from a saved EasyEDA Pro V4 PCB document."""
from collections import Counter, defaultdict
import math

from .common import canonical, digest, number, parse, require, schema


TURN_EPS_DEG = 1e-7


def point(pair):
    require(isinstance(pair,list) and len(pair)==2,"expected [x,y]")
    return tuple(number(x,-1e6,1e6) for x in pair)


def name(value):
    require(isinstance(value,str) and 0<len(value)<=100 and value.isprintable() and value==value.strip(),
            "invalid reference or net")
    return value


def targets(group):
    schema(group,"axis refs start_mm pitch_mm")
    refs,axis = group["refs"],group["axis"]
    require(isinstance(refs,list) and 2<=len(refs)<=4096 and len(set(refs))==len(refs)
            and axis in ("x","y"),"invalid array")
    x,y = point(group["start_mm"])
    step = number(group["pitch_mm"],-1e4,1e4)
    require(abs(step)>=.001,"nonzero pitch required")
    return {name(ref):(x+i*step,y) if axis=="x" else (x,y+i*step) for i,ref in enumerate(refs)}


def array_metrics(groups,parts):
    require(isinstance(groups,list) and len(groups)<=1024,"invalid array list")
    result = []
    for group in groups:
        wanted = targets(group)
        require(wanted.keys()<=parts.keys(),"unknown component in array")
        deviations = {k:round(math.dist(parts[k]["at"],v),6) for k,v in wanted.items()}
        worst = max(deviations,key=deviations.get)
        axis = int(group["axis"]=="y")
        coords = [parts[k]["at"] for k in wanted]
        pitch_error = max(abs(b[axis]-a[axis]-group["pitch_mm"]) for a,b in zip(coords,coords[1:]))
        off_axis = max(abs(parts[k]["at"][1-axis]-v[1-axis]) for k,v in wanted.items())
        result.append(dict(first=group["refs"][0],count=len(wanted),axis=group["axis"],
                           max_offset_mm=deviations[worst],worst=worst if deviations[worst] else None,
                           pitch_error_mm=round(pitch_error,6),off_axis_mm=round(off_axis,6),
                           poses=len({parts[k]["pose"] for k in wanted})))
    return result


def octilinear(a,b):
    x,y = abs(b[0]-a[0]),abs(b[1]-a[1])
    return min(x,y,abs(x-y))<=1e-7


def turn_degrees(a,p,b):
    """Unsigned change of direction along a -> p -> b, independent of LINE order and length."""
    incoming = math.atan2(p[1]-a[1],p[0]-a[0])
    outgoing = math.atan2(b[1]-p[1],b[0]-p[0])
    return abs(math.degrees(math.remainder(outgoing-incoming,math.tau)))


def records(raw,counts):
    board = False
    boards = 0
    seen = set()
    for line in raw.decode("utf-8-sig").splitlines():
        header,sep,body = line.partition("||")
        require(sep,"unsupported PCB record")
        h = parse(header)
        kind = h["type"]
        if kind=="DOCHEAD":
            board = parse(body.removesuffix("|"))["docType"]=="PCB"
            boards += int(board)
            require(boards<=1,"expected one PCB document")
            continue
        if not board:
            continue
        if kind not in ("COMPONENT","ATTR","LINE","VIA","LAYER"):
            counts["other_records"][kind] += 1
            continue
        key = (kind,h["id"])
        require(key not in seen,"ambiguous PCB record history")
        seen.add(key)
        if body=="|":
            counts["empty_records"][kind] += 1
            continue
        yield kind,h["id"],parse(body.removesuffix("|"))
    require(boards==1,"no PCB document")


def inspect(path,groups,short_mm):
    require(path.suffix.lower()==".epcb2" and not path.is_symlink() and path.is_file()
            and 0<path.stat().st_size<=32*2**20,"need a saved .epcb2 file up to 32 MiB")
    number(short_mm,.001,100)
    raw = path.read_bytes()
    info = dict(empty_records=Counter(),other_records=Counter())
    components,labels,layers = {},{},set()
    widths,lines,by_layer = defaultdict(list),defaultdict(list),defaultdict(list)
    short,skew,vias = Counter(),Counter(),Counter()
    spots = {"short":[],"non_octilinear":[],"right_or_tighter":[],"foldback":[]}

    def locate(reason,net,layer,x,y):
        if len(spots[reason])<64:
            spots[reason].append(dict(net=net,layer=layer,x_mm=round(x*.0254,6),y_mm=round(y*.0254,6)))
    joints = defaultdict(list)
    holes = set()
    for kind,uid,v in records(raw,info):
        if kind=="LAYER" and v["use"] is True:
            if v["layerType"] in ("TOP","BOTTOM","SIGNAL","POWER","PLANE"):
                require(type(v["layerId"]) is int and v["layerId"] not in layers,"invalid active layer")
                layers.add(v["layerId"])
        elif kind=="COMPONENT":
            x,y = point([v["x"],v["y"]])
            components[uid] = dict(at=(x*.0254,y*.0254),pose=(v["layerId"],number(v["angle"],-360,360)))
        elif kind=="ATTR" and v["key"]=="Designator":
            parent = v["parentId"]
            require(parent not in labels and type(v["valueVisible"]) is bool,"ambiguous designator")
            labels[parent] = (name(v["value"]),v["valueVisible"],number(v["angle"],-360,360)%360)
        elif kind=="VIA":
            net = name(v["netName"])
            holes.add((net,point([v["centerX"],v["centerY"]])))
            vias[net] += 1
        elif kind=="LINE":
            net,layer = name(v["netName"]),v["layerId"]
            a,b = (point([v[p+"X"],v[p+"Y"]]) for p in ("start","end"))
            length = math.dist(a,b)*.0254
            require(length>0,"zero-length line: "+net)
            widths[number(v["width"],.001,1e5)].append(length)
            lines[net].append(length)
            by_layer[layer].append(length)
            joints[net,layer,a].append(b)
            joints[net,layer,b].append(a)
            if length<short_mm:
                short[net] += 1
                locate("short",net,layer,*a)
            if not octilinear(a,b):
                skew[net] += 1
                locate("non_octilinear",net,layer,*a)
    require(components and labels.keys()==components.keys() and lines and by_layer.keys()<=layers
            and all(p["pose"][0] in layers for p in components.values()),
            "incomplete designators or active routing layers")
    parts = {labels[k][0]:v for k,v in components.items()}
    require(len(parts)==len(components),"duplicate designator")
    # Only two LINE ends on the same net and layer. A pad or an interior tap may still exist.
    turns = dict(straight=0,turn_45=0,foldback=0,other=0)
    right_or_tighter,foldbacks = Counter(),Counter()
    for (net,layer,p),ends in joints.items():
        if len(ends)!=2 or (net,p) in holes:
            continue
        angle = turn_degrees(ends[0],p,ends[1])
        if angle<=TURN_EPS_DEG:
            turns["straight"] += 1
        elif abs(angle-45)<=TURN_EPS_DEG:
            turns["turn_45"] += 1
        elif 180-angle<=TURN_EPS_DEG:
            turns["foldback"] += 1
            foldbacks[net] += 1
            locate("foldback",net,layer,*p)
        else:
            turns["other"] += 1
        if angle>=90-TURN_EPS_DEG:
            right_or_tighter[net] += 1
            locate("right_or_tighter",net,layer,*p)
    def total(rows):
        return round(math.fsum(rows),6)
    def top(counter):
        return dict(sorted(counter.items(),key=lambda kv:(-kv[1],kv[0]))[:8])
    arrays = array_metrics(groups,parts) if groups is not None else "NOT_RUN"
    require(arrays,"empty group specification")
    return dict(status="HOLD",scope="saved PCB, LINE and VIA statistics only; no connectivity or clearance proof",
                pcb_sha256=digest(raw),groups_sha256=digest(canonical(groups)) if groups else None,
                components=len(parts),arrays=arrays,enabled_copper_ids=sorted(layers),
                visible_designator_angles=dict(Counter(str(angle) for _,on,angle in labels.values() if on)),
                hidden_designators=sum(not on for _,on,_ in labels.values()),
                lines=sum(map(len,lines.values())),length_mm=total(v for row in lines.values() for v in row),
                by_layer_mm={str(k):total(v) for k,v in sorted(by_layer.items())},
                by_width_mil_length_mm={str(k):total(v) for k,v in sorted(widths.items())},
                short_mm=short_mm,short_segments=sum(short.values()),non_octilinear=sum(skew.values()),
                vias=sum(vias.values()),two_line_turns=turns,two_line_bends=sum(turns.values())-turns["straight"],
                right_or_tighter=sum(right_or_tighter.values()),review_nets=dict(
                    short=top(short),non_octilinear=top(skew),right_or_tighter=top(right_or_tighter),
                    foldback=top(foldbacks),vias=top(vias)),
                first_64_per_kind=spots,coverage=info,native_drc="NOT_RUN",
                silk_clearance="NOT_RUN",write_authority="none")
