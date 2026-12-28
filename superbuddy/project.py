"""Generate only the bounded bridge from an in-memory design, then read actual files back."""
from collections import defaultdict
import csv
from pathlib import Path
import shutil
import subprocess
import tempfile

from .common import canonical, digest, inventory, parse, read, require, unique, write
from .runtime import BUILDER, isolated, node, stage_builder


FILES = {"SuperBuddyLab.eprj3","pcb/PCB1.epcb2","sch/Schematic1/Schematic1.ecfg",
         "sch/Schematic1/Schematic1.evar","sch/Schematic1/P1.esch2"}


def records(path,kind):
    groups = {}
    group = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        head,body = line.split("||",1)
        require(body.endswith("|"), "truncated record")
        key, row = parse(head),parse(body[:-1]) if body!="|" else None
        if key["type"]=="DOCHEAD":
            uid = row["uuid"]
            require(uid and uid not in groups,"ambiguous document")
            group = defaultdict(dict)
            groups[uid] = row["docType"],group
        else:
            require(group is not None,"missing document")
            table = group[key["type"]]
            require(key["id"] not in table,"duplicate record ID")
            table[key["id"]] = row
    (uid,drawing), = [(k,g) for k,(doc,g) in groups.items() if doc==kind]
    return uid,drawing,groups


def terminals(design):
    return unique((f"{item['id']}.{pin}",net) for item in design["parts"] for pin,net in item["pins"].items())


def inspect(project, design):
    hashes = inventory(project)
    require(set(hashes)==FILES and not (project/"sch/Schematic1/Schematic1.evar").stat().st_size,
            "partial project or alternate variant")
    require(read(project/"SuperBuddyLab.eprj3")["name"]==design["name"],"wrong project")
    config,sch,_ = records(project/"sch/Schematic1/Schematic1.ecfg","SCH")
    _,page,symbols = records(project/"sch/Schematic1/P1.esch2","SCH_PAGE")
    _,pcb,lib = records(project/"pcb/PCB1.epcb2","PCB")
    def meta(doc):
        row, = doc["META"].values()
        return row
    require(meta(page)["schematic"]==config and meta(sch)["board"]==meta(pcb)["board"] and
            meta(pcb)["board"],"mixed documents")
    connections, uidsets, footprints = {}, [], {}
    for source,section in ((page,"sch"),(pcb,"pcb")):
        attributes = unique(((r["parentId"],r["key"]),r["value"]) for r in source["ATTR"].values()
                            if r and r["key"] in ("Designator","Unique ID","Footprint","NET","Device"))
        owners = unique((v,k) for (k,tag),v in attributes.items() if tag=="Designator")
        require(set(owners)==set(design[section]["place"]),"changed references")
        uids = {}
        for part in design["parts"]:
            ref = part["id"]
            key = owners[ref]
            item = source["COMPONENT"][key]
            is_pcb = section=="pcb"
            angle = item["angle" if is_pcb else "rotation"]
            require([item["x"],item["y"],angle]==design[section]["place"][ref] and
                    (item["pinSwap"] is False and item["layerId"]==1 if is_pcb else item["isMirror"] is False),
                    "position, side or orientation changed: "+ref)
            device = parse(item["attrs"]["DeviceName"])
            require(device["name"]==part["name"] and device["uuid"]==attributes[key,"Device"],"device mismatch")
            uids[ref] = item["attrs"]["Unique ID"] if is_pcb else attributes[key,"Unique ID"]
            if is_pcb:
                require(attributes[key,"Footprint"]==footprints[ref] and item["locked"] is False,
                        "footprint binding or lock changed")
                kind,fp = lib[attributes[key,"Footprint"]]
                require(kind=="FOOTPRINT" and meta(fp)["title"]==part["footprint"]["name"],"footprint binding")
                pads = unique((v["num"],(i,v)) for i,v in fp["PAD"].items())
                require(pads.keys()==part["pins"].keys(),"physical pad set")
                for pin,x,y,w,h in part["footprint"]["pads"]:
                    ident,pad = pads[pin]
                    shape = pad["defaultPad"]
                    require([pad["centerX"],pad["centerY"],shape["width"],shape["height"]]==[x,y,w,h] and
                            shape["padType"]=="RECT" and not shape.get("radius") and pad["layerId"]==1 and
                            pad["hole"] is None and not pad["specialPad"] and
                            not any(pad[k] for k in ("padAngle","padOffsetX","padOffsetY")),"pad geometry")
                    address = canonical(["PAD_NET",key,pin,ident]).decode()
                    connections[ref+"."+pin] = pcb["PAD_NET"][address]["padNet"]
                    pos = [item["x"]+x,item["y"]+y]
                    require(any(t["layerId"]==1 and t["netName"]==connections[ref+"."+pin] and
                                pos in ([t["startX"],t["startY"]],[t["endX"],t["endY"]])
                                for t in pcb["LINE"].values()),"track misses physical pad")
            else:
                kind,definition = symbols[device["uuid"]]
                require(kind=="DEVICE","schematic part identity")
                info = meta(definition)["attributes"]
                footprints[ref] = info["Footprint"]
                kind,sym = symbols[info["Symbol"]]
                require(kind=="SYMBOL" and meta(sym)["title"]==part["symbol"]["name"],"symbol binding")
                pins = unique(((a["parentId"],a["key"]),a["value"]) for a in sym["ATTR"].values()
                              if a and a["key"] in ("Pin Number","Pin Name"))
                pairs = unique((pins[n,"Pin Number"],pins[n,"Pin Name"]) for n in sym["PIN"])
                require(pairs==part["pins"],"pin number or symbol function changed")
                for n,pin in sym["PIN"].items():
                    endpoint = (item["x"]+pin["x"],item["y"]+pin["y"])
                    require(any(attributes[v["lineGroup"],"NET"]==pins[n,"Pin Name"] and
                                endpoint in ((v["startX"],v["startY"]),(v["endX"],v["endY"]))
                                for v in page["LINE"].values()),"wire misses actual symbol pin")
        if section=="sch":
            expected = sorted((w["net"],*a,*b) for w in design["sch"]["wires"]
                              for a,b in zip(w["points"],w["points"][1:]))
            actual = sorted((attributes[v["lineGroup"],"NET"],v["startX"],v["startY"],v["endX"],v["endY"])
                            for v in page["LINE"].values())
            require(actual==expected,"schematic wire or label changed")
        require(all(uids.values()) and len(set(uids.values()))==len(owners),"ambiguous component UID")
        uidsets.append(uids)
    require(uidsets[0]==uidsets[1] and connections==terminals(design) and
            len(pcb["PAD_NET"])==len(connections),"schematic / PCB identity or physical pins")
    layers = sorted(v["layerId"] for v in pcb["LAYER"].values() if v["use"] is True and
                    v["layerType"] in ("TOP","BOTTOM","SIGNAL","PLANE"))
    physical = sorted(parse(k)[1] for k in pcb["LAYER_PHYS"] if parse(k)[1] in layers)
    require(layers==[1,2,15,16] and not any(pcb[t] for t in
            ("ARC","PAD","REGION","FILL","POUR","POURED","TRACK")),"unsupported layer or copper records")
    outline, = pcb["POLY"].values()
    require(outline["layerId"]==11 and outline["polyType"]=="BOARD_OUTLINE" and
            outline["path"]==["R",0,design["board"]["height"],design["board"]["width"],design["board"]["height"],0,0],
            "board dimensions")
    tracks = sorted((t["netName"],t["layerId"],t["width"],t["startX"],t["startY"],t["endX"],t["endY"])
                    for t in pcb["LINE"].values())
    vias = sorted((t["netName"],t["viaType"],t["viaDiameter"],t["holeDiameter"],t["centerX"],t["centerY"])
                  for t in pcb["VIA"].values())
    require(tracks==sorted((t["net"],t["layer"],t["width"],*t["points"][0],*t["points"][1])
                           for t in design["pcb"]["tracks"]),"track width or path changed")
    require(vias==sorted((t["net"],"NORMAL",t["diameter"],t["drill"],*t["at"])
                         for t in design["pcb"]["vias"]),"via geometry changed")
    for net,_,outer,_,x,y in vias:
        touching = {layer for name,layer,width,x1,y1,x2,y2 in tracks if name==net and
                    x1<=x<=x2 and y1==y2 and 2*abs(y-y1)+outer<=width}
        require(len(touching)==3,"via row not fully inside all three rail widths")
    return dict(pins=connections,uid=uidsets[0],tracks=len(tracks),vias=len(vias),layers=layers,
                physical_copper_records=physical,project_sha256=digest(canonical(hashes)))


def emit(dest, design):
    exe = node()
    require(exe,"NOT_RUN: Node 26+ required for restricted .eprj3 execution")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        stage_builder(root/"engine")
        src = root/"design.json"
        write(src,design)
        project = root/"candidate"
        def call(tool,*args):
            cmd = [exe,"--permission","--allow-fs-read="+str(root),"--allow-fs-write="+str(root),
                   root/"engine/scripts"/(tool+".js"),"--dir",project,*args]
            r = subprocess.run(cmd,cwd=root,env=isolated(root),capture_output=True,timeout=45)
            require(r.returncode==0,tool+" rejected candidate: "+r.stderr[-260:].decode("utf8","replace"))
            return r.stdout
        geometry = parse(call("build","--design",src,"--geometry"))
        for group,points,key in (("parts","pins","sheetAt"),("footprints","pads","boardAt")):
            paths = design["sch"]["wires"] if group=="parts" else design["pcb"]["tracks"]
            ends = {(g["net"],*q) for g in paths for q in g["points"]}
            items = [p for c in geometry[group] for p in c[points]]
            require(len(items)==8 and all((p["net"],*p[key]) in ends for p in items),"displaced pin")
        call("build","--design",src,"--plan")
        call("build","--design",src,"--report",root/"builder.json")
        r = read(root/"builder.json")
        require(r["audit"]["ok"] is True and not r["issues"] and r["netcheck"]["match"] is True and
                not r["netcheck"]["issues"] and not r["drc"]["skipped"] and r["drc"]["mode"]=="routed" and
                not any(r[k]["errors"] for k in ("erc","lint","validate","drc")),"builder incomplete or failed")
        require(not any(r[k]["warnings"] for k in ("erc","lint","validate")) and
                all(f["code"]=="D006" for f in r["drc"]["findings"]) and
                r["drc"]["warnings"]==len(r["drc"]["findings"]),"unexpected offline warning")
        checks = {}
        for label,args in (("sch",[]),("pcb",["--pcb"])):
            view, = parse(call("netlist","--json",*args))
            nets = unique((p["ref"]+"."+p["num"],n["name"]) for n in view["nets"] for p in n["pins"])
            require(not view.get("unconnected") and nets==terminals(design),"netlist mismatch: "+label)
            checks[label] = nets
        require(unique((b["ref"],(b["value"],b["footprint"])) for b in r["bom"])==
                {p["id"]:(p["value"],"FP_"+p["footprint"]["name"]) for p in design["parts"]},"BOM mismatch")
        raw = inspect(project,design)
        shutil.copytree(project,dest/"candidate")
        require(inventory(project)==inventory(dest/"candidate"),"published files differ")
        return dict(upstream=BUILDER,raw=raw,netlists=checks,offline_drc=r["drc"]["findings"],
                    offline_erc=r["erc"]["warnings"],native_eda="NOT_RUN")


def bom(path,design):
    with path.open("x",encoding="utf8",newline="") as f:
        table = csv.writer(f)
        table.writerow(["ref","role","footprint","purchase","assembly"])
        for p in design["parts"]:
            table.writerow([p["id"],p["value"],p["footprint"]["name"],"NO_CATALOG_PART","WIRE_LANDS_ONLY"])
