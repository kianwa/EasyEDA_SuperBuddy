"""Bounded, single-layer ECO proposals. No editor calls, layer changes or rule tuning."""
from copy import deepcopy
import hashlib
import math
import os
from pathlib import Path
import subprocess

from . import VERSION
from .common import canonical, digest, inventory, number, parse, publish, read, require, schema
from .layout import array_metrics, name, octilinear, point, targets
from .tidy_view import comparison, review


PROTOCOL = "superbuddy/layout/1"


def units(x):
    # Inputs are on a micron grid; half-microns allow exact radii and half widths.
    um = round(number(x,-1e4,1e4)*1000)
    require(x==um/1000,"geometry must be in mm with at most three decimals")
    return 2*um


def size(x):
    value = units(x)
    require(value>0,"positive dimension required")
    return value


def xy(pair):
    x,y = point(pair)
    return units(x),units(y)


def mm(p):
    return [x/2000 for x in p]


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def dot(a,b,c):
    return (b[0]-a[0])*(c[0]-a[0])+(b[1]-a[1])*(c[1]-a[1])


def near(p,a,b,gap):
    if dot(a,b,p)<=0:
        return dot(a,p,p)<=gap**2
    if dot(b,a,p)<=0:
        return dot(b,p,p)<=gap**2
    return cross(a,b,p)**2<=gap**2*dot(a,b,b)


def clash(a,b,c,d,gap):
    if any(max(a[i],b[i])+gap<min(c[i],d[i]) or max(c[i],d[i])+gap<min(a[i],b[i]) for i in (0,1)):
        return False
    if cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0:
        return True
    return near(a,c,d,gap) or near(b,c,d,gap) or near(c,a,b,gap) or near(d,a,b,gap)


def hits_box(a,b,box,gap):
    x,y,u,v = box
    # Conservative square expansion; test the projections on both box axes and the line normal.
    x,y,u,v = x-gap,y-gap,u+gap,v+gap
    if max(a[0],b[0])<x or min(a[0],b[0])>u or max(a[1],b[1])<y or min(a[1],b[1])>v:
        return False
    sides = [cross(a,b,p) for p in ((x,y),(x,v),(u,y),(u,v))]
    return min(sides)<=0<=max(sides)


def validate(spec):
    schema(spec,"protocol layer window_mm clearance_mm short_mm keepouts parts groups movable routes reroute")
    require(spec["protocol"]==PROTOCOL and type(spec["layer"]) is int and 1<=spec["layer"]<=64,
            "expected one declared routing layer")
    width,height = xy(spec["window_mm"])
    gap = size(spec["clearance_mm"])
    size(spec["short_mm"])
    require(min(width,height)>2*gap,"invalid window")
    parts,routes,groups = spec["parts"],spec["routes"],spec["groups"]
    require(isinstance(parts,dict) and 2<=len(parts)<=64 and isinstance(routes,dict) and 1<=len(routes)<=48
            and isinstance(groups,list) and len(groups)<=12,"expected a small local window")
    require(isinstance(spec["keepouts"],list) and len(spec["keepouts"])<=128,"invalid keepouts")
    for box in spec["keepouts"]:
        require(isinstance(box,list) and len(box)==4,"expected rectangular keepout")
        x,y,u,v = map(units,box)
        require(0<=x<u<=width and 0<=y<v<=height,"keepout outside window")
    for key,items in (("movable",parts),("reroute",routes)):
        ids = spec[key]
        require(isinstance(ids,list) and len(ids)==len(set(ids)) and set(ids)<=items.keys(),"bad "+key+" whitelist")
    aligned = {}
    for g in groups:
        wanted = targets(g)
        xy(g["start_mm"])
        units(g["pitch_mm"])
        for ref,p in wanted.items():
            require(ref in parts and ref not in aligned,"duplicate or unknown array member")
            aligned[ref] = mm(xy([round(x,9) for x in p]))
    require(set(spec["movable"])<=aligned.keys(),"movable parts require explicit target sites")
    pads = {}
    for ref,part in parts.items():
        schema(part,"at size angle pads")
        require("." not in name(ref) and type(part["angle"]) is int and part["angle"] in (0,90,180,270),
                "expected a fixed orthogonal pose: "+ref)
        xy(part["at"])
        w,h = map(size,point(part["size"]))
        require(isinstance(part["pads"],dict) and 1<=len(part["pads"])<=96,"pads required")
        for pin,pad in part["pads"].items():
            require("." not in name(pin) and isinstance(pad,list) and len(pad)==3,"invalid circular pad envelope")
            dx,dy,d = units(pad[0]),units(pad[1]),size(pad[2])
            require(2*abs(dx)+d<=w and 2*abs(dy)+d<=h,"pad outside courtyard: "+ref)
            pads[ref+"."+pin] = d
    used = set()
    for net,r in routes.items():
        name(net)
        schema(r,"ends kind width_mm points")
        require(r["kind"] in ("signal","protected") and
                (net not in spec["reroute"] or r["kind"]=="signal"),"protected path: "+net)
        require(isinstance(r["ends"],list) and len(r["ends"])==2 and
                len({p.split(".")[0] for p in r["ends"]})==2,"two distinct components required")
        for pin in r["ends"]:
            require(pin in pads and pin not in used and size(r["width_mm"])<=pads[pin],
                    "unknown, shared or undersized pad: "+pin)
            used.add(pin)
            require(pin.split(".")[0] not in spec["movable"] or net in spec["reroute"],
                    "moving a locked endpoint: "+pin)
        require(isinstance(r["points"],list) and 2<=len(r["points"])<=32,"invalid line chain")
    require(used==pads.keys(),"unassigned pads; only complete two-terminal paths supported")
    require(sum(len(r["points"])-1 for r in routes.values())<=256,"split into smaller windows")
    return aligned


def rust_gap(rows,gap):
    """Return the first (later, earlier) collision, or None. No PATH lookup."""
    binary = Path(os.environ["SUPERBUDDY_RUST"])
    require(binary.is_absolute() and binary.is_file() and not binary.is_symlink(),
            "expected absolute path to reviewed Rust engine")
    require(hashlib.sha256(binary.read_bytes()).hexdigest()==os.getenv("SUPERBUDDY_RUST_SHA256"),
            "Rust engine digest mismatch")
    workers = int(os.getenv("SUPERBUDDY_THREADS","4"))
    require(1<=workers<=64,"expected 1..64 workers")
    payload = "".join(f"{x} {y} {r}\n" for x,y,r in rows)
    token = hashlib.sha256(f"{gap}\n{payload}".encode()).hexdigest()
    data = f"SBPAD1 {token} {workers} {gap} {len(rows)}\n"+payload
    try:
        reply = subprocess.run([str(binary)],input=data.encode(),capture_output=True,timeout=15,check=True)
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError("Rust clearance check failed") from exc
    fields = reply.stdout.decode("ascii").split()
    require(fields[:2]==["SBPAD1",token],"wrong clearance response")
    if fields[2:]==["CLEAR"]:
        return None
    require(len(fields)==5 and fields[2]=="HIT","incomplete clearance response")
    i,j = map(int,fields[3:])
    require(0<=j<i<len(rows),"bad clearance indices")
    x,y,r = rows[i]
    a,b,s = rows[j]
    require((x-a)**2+(y-b)**2<=(gap+r+s)**2,"unconfirmed pad collision")
    return i,j


def geometry(spec):
    width,height = xy(spec["window_mm"])
    gap = size(spec["clearance_mm"])
    boxes = {("keepout",i):tuple(map(units,box)) for i,box in enumerate(spec["keepouts"])}
    pads = {}
    native = "SUPERBUDDY_RUST" in os.environ
    if native:
        rows = []
        for part in spec["parts"].values():
            x,y = xy(part["at"])
            rows.extend((x+units(dx),y+units(dy),size(d)//2) for dx,dy,d in part["pads"].values())
        try:
            hit = rust_gap(rows,gap)
        except ValueError as exc:
            # A worker failure must abort optimize, not reject just one candidate.
            raise OSError(str(exc)) from exc
    for ref,part in spec["parts"].items():
        x,y = xy(part["at"])
        w,h = [size(d)//2 for d in part["size"]]
        require(x-w>gap and y-h>gap and x+w<width-gap and y+h<height-gap,"edge: "+ref)
        for key,(a,b,c,d) in boxes.items():
            require(x+w+gap<a or y+h+gap<b or x-w-gap>c or y-h-gap>d,
                    f"courtyard: {ref} / {key}")
        boxes[ref] = x-w,y-h,x+w,y+h
        for key,(dx,dy,diameter) in part["pads"].items():
            pin = ref+"."+key
            center,radius = (x+units(dx),y+units(dy)),size(diameter)//2
            # Raise at the original position so edge/courtyard errors keep priority.
            if native:
                if hit is not None and hit[0]==len(pads):
                    raise ValueError("pad gap: "+pin+" / "+list(pads)[hit[1]])
            else:
                for other,(p,r) in pads.items():
                    require(dot(center,p,p)>(gap+radius+r)**2,"pad gap: "+pin+" / "+other)
            pads[pin] = center,radius
    return width,height,gap,boxes,pads


def check(net,route,path,geo,others):
    w,h,gap,boxes,pads = geo
    start,end = route["ends"]
    require(path[0]==pads[start][0] and path[-1]==pads[end][0],"pad endpoint: "+net)
    radius = size(route["width_mm"])//2
    edges = list(zip(path,path[1:]))
    require(all(gap+radius<x<w-gap-radius and gap+radius<y<h-gap-radius for x,y in path),"edge: "+net)
    for i,(a,b) in enumerate(edges):
        require(a!=b and octilinear(a,b),"zero or unsupported angle: "+net)
        if i:
            require(cross(a,path[i-1],b)!=0 or dot(a,path[i-1],b)<0,"backtracking: "+net)
        for key,box in boxes.items():
            if (not i and key==start.split(".")[0]) or (i==len(edges)-1 and key==end.split(".")[0]):
                continue
            require(not hits_box(a,b,box,gap+radius),f"obstacle: {net} / {key}")
        for pin,(p,r) in pads.items():
            if (not i and pin==start) or (i==len(edges)-1 and pin==end):
                continue
            require(not near(p,a,b,r+radius+gap),"pad clearance: "+net+" / "+pin)
        for c,d in edges[:max(0,i-1)]:
            require(not clash(a,b,c,d,0),"self-crossing: "+net)
        for key,(other,r) in others.items():
            for c,d in zip(other,other[1:]):
                require(not clash(a,b,c,d,gap+radius+r),"copper clearance: "+net+" / "+key)
    return path,radius


def stats(path,short):
    lengths = [math.dist(a,b) for a,b in zip(path,path[1:])]
    turns = [(a,b,c) for a,b,c in zip(path,path[1:],path[2:]) if cross(b,a,c)]
    dx,dy = sorted(abs(a-b) for a,b in zip(path[0],path[-1]))
    length = math.fsum(lengths)
    return dict(length_mm=round(length/2000,9),extra_mm=round(max(0,length-dy-dx*(math.sqrt(2)-1))/2000,9),
                bends=len(turns),tight=sum(dot(b,a,c)>=0 for a,b,c in turns),
                short=sum(v<short for v in lengths),segments=len(lengths))


def paths(a,b):
    if octilinear(a,b):
        yield [a,b]
        return
    dx,dy = b[0]-a[0],b[1]-a[1]
    span = min(abs(dx),abs(dy))
    step = (span if dx>0 else -span,span if dy>0 else -span)
    tail = dx-step[0],dy-step[1]
    # Leave the diagonal at either end or in the middle of the fan-out.
    for t in (0,1,2):
        p = a[0]+tail[0]*t//2,a[1]+tail[1]*t//2
        q = p[0]+step[0],p[1]+step[1]
        if all(n%2==0 for n in (*p,*q)):
            yield [a]+([p] if p!=a else [])+([q] if q!=b else [])+[b]


def exits(path):
    # A tidier middle is not a reason to change the direction of escape at a pad.
    return tuple((x>y)-(x<y) for p,q in ((path[1],path[0]),(path[-2],path[-1])) for x,y in zip(p,q))


def shortcuts(path):
    # Keep a required detour around an obstacle, but try bypassing unnecessary internal jogs.
    for left in range(1,len(path)-3):
        for right in range(len(path)-2,left+1,-1):
            if octilinear(path[left],path[right]):
                yield path[:left+1]+path[right:]


def measure(spec):
    geo = geometry(spec)
    done,rows = {},{}
    for net,route in spec["routes"].items():
        path = [xy(p) for p in route["points"]]
        done[net] = check(net,route,path,geo,done)
        rows[net] = stats(path,size(spec["short_mm"]))
    parts = {k:dict(at=p["at"],pose=p["angle"]) for k,p in spec["parts"].items()}
    groups = array_metrics(spec["groups"],parts)
    totals = {k:round(math.fsum(r[k] for r in rows.values()),6) if k.endswith("_mm")
              else sum(r[k] for r in rows.values()) for k in next(iter(rows.values()))}
    totals["alignment_mm"] = max((g["max_offset_mm"] for g in groups),default=0)
    totals["pitch_error_mm"] = max((g["pitch_error_mm"] for g in groups),default=0)
    return dict(totals=totals,groups=groups,nets=rows)


def propose(source,sites,before):
    candidate = deepcopy(source)
    for ref,pos in sites.items():
        candidate["parts"][ref]["at"] = pos
    geo = geometry(candidate)
    pads,short = geo[-1],size(source["short_mm"])
    routes = candidate["routes"]
    # Reserve unchanged paths. Moving paths must all reconnect, or this whole trial is rejected.
    reserved = {}
    for net,r in routes.items():
        if not any(pin.split(".")[0] in sites for pin in r["ends"]):
            reserved[net] = ([xy(p) for p in r["points"]],size(r["width_mm"])//2)
    for net in source["reroute"]:
        r = routes[net]
        a,b = (pads[k][0] for k in r["ends"])
        old = reserved.pop(net,None)
        original = [xy(p) for p in r["points"]]
        options = ([original] if old else [])+list(paths(a,b))
        if old:
            options.extend(shortcuts(original))
        best,reason = None,"would regress"
        for path in options:
            if exits(path)!=exits(original):
                continue
            row = stats(path,short)
            if any(v>before["nets"][net][k] for k,v in row.items()):
                continue
            try:
                checked = check(net,r,path,geo,reserved)
            except ValueError as exc:
                reason = str(exc)
                continue
            cost = (row["length_mm"],row["tight"],row["bends"],row["short"],row["segments"])
            if best is None or cost<best[0]:
                best = cost,checked
        require(best is not None,"no local path: "+net+" / "+reason)
        reserved[net] = best[1]
        if best[1]!=old:
            r["points"] = [mm(p) for p in best[1][0]]
    return candidate


def optimize(spec):
    spec = parse(canonical(spec))
    aligned = validate(spec)
    before = measure(spec)
    moves = {k:aligned[k] for k in spec["movable"] if aligned[k]!=spec["parts"][k]["at"]}
    options = {"original":{},"routes":{}}
    if moves:
        options["aligned"] = moves
        if len(spec["groups"])>1:
            for i,g in enumerate(spec["groups"]):
                subset = {k:moves[k] for k in g["refs"] if k in moves}
                if subset and subset!=moves:
                    options[f"group-{i+1}"] = subset
    best,trials = None,{}
    for key,sites in options.items():
        try:
            candidate = spec if key=="original" else propose(spec,sites,before)
            after = before if key=="original" else measure(candidate)
            require(all(new[m]<=old[m] for new,old in zip(after["groups"],before["groups"])
                        for m in ("pitch_error_mm","max_offset_mm","off_axis_mm")),"array would regress")
        except ValueError as exc:
            trials[key] = dict(blocked=str(exc))
            continue
        totals = after["totals"]
        trials[key] = dict(metrics=totals)
        rank = (math.fsum(g["max_offset_mm"] for g in after["groups"]),totals["pitch_error_mm"],totals["length_mm"],
                totals["tight"],totals["bends"],totals["short"],totals["segments"])
        if best is None or rank<best[0]:
            best = rank,key,candidate,after,sites
    _,selected,candidate,after,sites = best
    changed = [k for k,r in candidate["routes"].items() if r!=spec["routes"][k]]
    report = dict(protocol=PROTOCOL,version=VERSION,status="HOLD",write_authority="none",
                  state="unchanged" if selected=="original" else "candidate-unverified",
                  input_sha256=digest(canonical(spec)),selected=selected,trials=trials,
                  before=before["totals"],after=after["totals"],moved=list(sites),rerouted=changed,
                  scope="declared single-layer geometry only",native_drc="NOT_RUN",
                  return_path="NOT_RUN",factory="NOT_RUN",bench="NOT_RUN")
    return report,dict(before=before,after=after),candidate


def documents(spec):
    raw = canonical(spec)
    require(len(raw)<=2**20,"oversized local window")
    report,details,candidate = optimize(spec)
    files = {"window.json":raw,"proposal.json":canonical(candidate),"metrics.json":canonical(details),
             "comparison.svg":comparison(spec,candidate,report).encode(),
             "REVIEW_HOLD.md":review(spec,report).encode()}
    return report,files


def run(spec,out):
    def build(folder):
        report,files = documents(spec)
        for key,data in files.items():
            (folder/key).write_bytes(data)
        return report
    return publish(out,build)


def verify(folder,receipt):
    root = folder.absolute()
    marker = root/"receipt.json"
    actual = read(marker)
    require(digest(marker.read_bytes())==receipt,"receipt digest differs")
    report,files = documents(read(root/"window.json"))
    hashes = {k:digest(data) for k,data in files.items()}
    require(inventory(root,["receipt.json"])==hashes and
            canonical(actual)==canonical(dict(status="HOLD",files=hashes,report=report)),"layout replay differs")
    return report
