"""Read-only comparison of JLCEDA v2 netlists and a single populated variant."""
import csv
from io import BytesIO, StringIO
import math
from pathlib import PurePosixPath
import re
from zipfile import ZipFile

from .common import canonical, digest, number, parse, require, unique


def label(value,role):
    require(isinstance(value,str) and value.strip()==value and value and value.isprintable(),role+" missing or ambiguous")
    return value


def netlist(blob,schematic):
    data = parse(blob)
    require(data["version"]=="2.0.0" and isinstance(data["components"],dict) and data["components"],
            "expected nonempty JLCEDA v2 netlist")
    refs,pins = {},{}
    for uid,item in data["components"].items():
        props = item["props"]
        ref = label(props["Designator"],"designator")
        require(ref not in refs and label(uid,"UID")==props["Unique ID"],"duplicate designator or UID mismatch: "+ref)
        require(bool(props.get("Symbol"))==schematic,"wrong netlist role: "+ref)
        require(props["Convert to PCB"]==props["Add into BOM"]=="yes","unsupported population: "+ref)
        identity = {k:label(props[k],k+" at "+ref) for k in
                    ("Unique ID","Device","Footprint","FootprintName","Supplier Part","Manufacturer Part")}
        require(re.fullmatch(r"C\d+",identity["Supplier Part"]),"missing C number: "+ref)
        identity["Value"] = props.get("Value","")
        if "DeviceName" in props:
            identity["DeviceName"] = label(props["DeviceName"],"device name at "+ref)
        refs[ref] = identity
        mapping = item["pinInfoMap"]
        require(isinstance(mapping,dict) and mapping,"empty pin map: "+ref)
        for key,pin in mapping.items():
            name = ref+"."+label(key,"pin number")
            require(name not in pins and pin["number"]==key and pin.get("netAmbiguous",False) is False,
                    "duplicate or ambiguous pin: "+name)
            net = pin["net"]
            pins[name] = "" if net=="" else label(net,"net at "+name)
    return label(data["projectId"],"project ID"),refs,pins


def equal(a,b,role):
    require(isinstance(b,dict),role+" must be a mapping")
    diff = sorted(k for k in a.keys()|b.keys() if k not in a or k not in b or a[k]!=b[k])
    require(not diff,f"{role} mismatch ({len(diff)}): {', '.join(diff[:8])}")


def table(blob):
    text = blob.decode("utf-16" if blob.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
    data = csv.reader(StringIO(text,newline=""),delimiter="\t" if "\t" in text.partition("\n")[0] else ",",strict=True)
    header = next(data,[])
    require(header and len(set(header))==len(header) and all(header),"missing or duplicate columns")
    return [dict(zip(header,row,strict=True)) for row in data if row]


def order_data(bom,pnp,parts):
    groups = table(bom)
    orders = {}
    for row in groups:
        names = [ref.strip() for ref in row["Designator"].split(",")]
        require(int(row["Quantity"])==len(names),"BOM quantity mismatch: "+names[0])
        for ref in names:
            require(ref not in orders,"duplicate BOM designator: "+ref)
            orders[ref] = (row["Supplier Part"],row["Manufacturer Part"],row["Footprint"],row["Value"])
    equal({ref:(p["Supplier Part"],p["Manufacturer Part"],p["FootprintName"],p["Value"])
           for ref,p in parts.items()},orders,"BOM")
    placement = unique((r["Designator"],r) for r in table(pnp))
    equal({ref:order[2:] for ref,order in orders.items()},
          {ref:(p["Footprint"],p["Value"]) for ref,p in placement.items()},"placement")
    qualified = []
    for ref,p in placement.items():
        part = parts[ref]
        mpn = part["Manufacturer Part"]
        if p["Device"]!=mpn:
            # Pro can export a disambiguated library name. Never strip an arbitrary suffix.
            require(p["Device"]==part.get("DeviceName")==mpn+"_"+part["Supplier Part"],
                    "placement Device mismatch: "+ref)
            qualified.append(ref)
        for field in ("Supplier Part","Manufacturer Part"):
            if field in p:
                require(p[field]==parts[ref][field],f"placement {field} mismatch: {ref}")
        require(p["Layer"] in ("T","B") and int(p["Pins"])>0,"placement side or pads: "+ref)
        number(float(p["Rotation"]),-360,360)
        for axis in ("Ref X","Ref Y","Mid X","Mid Y"):
            require(p[axis].endswith("mm"),"export placement in mm")
            number(float(p[axis][:-2]),-1e5,1e5)
    return len(groups),placement,sorted(qualified)


def compare_geometry(board,placement,pins):
    require(isinstance(board,dict) and board.keys()==placement.keys(),"PCB readback designators differ")
    observed,total = {},0
    for ref,component in board.items():
        pos = placement[ref]
        angle = float(pos["Rotation"])-number(component["rot"],-360,360)
        require(type(component["layer"]) is int and component["layer"]=={"T":1,"B":2}[pos["Layer"]] and
                abs(math.remainder(angle,360))<=1e-6,
                "side/rotation mismatch: "+ref)
        for axis in "xy":
            mm = float(pos["Ref "+axis.upper()][:-2])
            require(abs(mm-number(component[axis],-4e6,4e6)*.0254)<=.001,"reference coordinate mismatch: "+ref)
        pads = component["pads"]
        require(len(pads)==int(pos["Pins"]),"physical pad count mismatch: "+ref)
        for pad in pads:
            require(isinstance(pad,list) and len(pad)>=5,"incomplete pad: "+ref)
            key = ref+"."+label(pad[0],"pad number")
            require(observed.setdefault(key,pad[4])==pad[4],"conflicting duplicate pad: "+key)
            total += 1
    equal(pins,observed,"pad/net")
    return total


def copper_files(blob,layers):
    require(type(layers) is int and 2<=layers<=64,"expected copper layer count required")
    with ZipFile(BytesIO(blob)) as archive:
        files = archive.infolist()
        require(0<len(files)<=512 and sum(i.file_size for i in files)<=128*2**20,"oversized fabrication archive")
        names = set()
        for f in files:
            path = PurePosixPath(f.filename)
            name = path.name.upper()
            require(not f.is_dir() and not path.is_absolute() and ".." not in path.parts and
                    "\\" not in f.filename and ":" not in f.filename and not f.flag_bits&1 and
                    name not in names and f.file_size>0,"invalid, empty or ambiguous fabrication member")
            names.add(name)
        require(archive.testzip() is None,"archive CRC failed")
    suffixes = [PurePosixPath(n).suffix for n in names]
    copper = [s for s in suffixes if re.fullmatch(r"\.G(?:TL|BL|\d+)",s)]
    expect = [".GTL",".GBL"]+[".G"+str(i) for i in range(1,layers-1)]
    require(sorted(copper)==sorted(expect) and ".GKO" in suffixes and ".DRL" in suffixes,
            "copper count, board outline or drill files differ")
    return dict(members=len(files),copper_layers=layers,crc="PASS",reverse_geometry="NOT_RUN")


def audit(sch,pcb,bom,pnp,gerber,layers,*,pins=None,board=None):
    paths = dict(schematic=sch,pcb=pcb,bom=bom,placement=pnp,gerber=gerber)
    if pins is not None:
        paths["intent"] = pins
    if board is not None:
        paths["readback"] = board
    blobs = {}
    for key,path in paths.items():
        require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=32*2**20,"invalid input: "+key)
        blobs[key] = path.read_bytes()
    project,parts,expected = netlist(blobs["schematic"],True)
    pid,items,actual = netlist(blobs["pcb"],False)
    require(pid==project,"netlists belong to different projects")
    equal(parts,items,"component")
    equal(expected,actual,"pin/net")
    if pins is not None:
        equal(expected,parse(blobs["intent"]),"design intent")
    empty = sum(not x for x in expected.values())
    groups,positions,qualified = order_data(blobs["bom"],blobs["placement"],parts)
    assembly_review = (sorted(ref for ref,p in positions.items() if p["SMD"]!="Yes")
                       if "SMD" in next(iter(positions.values())) else "NOT_RUN")
    pads = compare_geometry(parse(blobs["readback"]),positions,actual) if board is not None else None
    package = copper_files(blobs["gerber"],layers)
    hashes = {key:digest(value) for key,value in blobs.items()}
    findings = []
    if pins is None:
        findings.append("INTENT_NOT_CHECKED")
        if empty:
            findings.append("UNCLASSIFIED_EMPTY_PINS")
    if board is None:
        findings.append("PHYSICAL_PADS_AND_TRANSFORMS_NOT_CHECKED")
    # A footprint anchor can legitimately differ from its pick-up centre. The
    # board snapshot proves the anchor, not an independent offset in the CPL.
    for ref,p in sorted(positions.items()):
        if any(float(p["Mid "+axis][:-2])!=float(p["Ref "+axis][:-2]) for axis in "XY"):
            findings.append("PICKUP_CENTER_REVIEW:"+ref)
    return dict(status="HOLD",scope="offline export consistency only",input_sha256=hashes,
                pin_map_sha256=digest(canonical(expected)),components=len(items),logical_pins=len(expected),
                empty_pins=empty,nets=len(set(expected.values())-{""}),intent="MATCH" if pins else "NOT_RUN",
                physical_pads=pads,bom_groups=groups,placements=len(positions),gerber=package,
                supplier_qualified_devices=qualified,smd_flag_review=assembly_review,
                findings=findings,native_checks="NOT_RUN",stock="NOT_RUN",factory="NOT_RUN",bench="NOT_RUN")
