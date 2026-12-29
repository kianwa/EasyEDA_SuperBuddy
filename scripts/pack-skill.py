#!/usr/bin/env python3
"""Check the public source tree and build only the installable Skill and read-only extension."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from deploy import EXTENSION, FILES, NAME, REPO_ONLY, payload
from superbuddy import CONNECTOR_VERSION, VERSION, cost, tidy
from superbuddy.bridge import extension
from superbuddy.common import ROOT, canonical, digest, inventory, new_output, read, require
from superbuddy.evaluation import cases, fixture, replay, suite_id
from superbuddy.flow import freeze
from superbuddy.routing import ROUTES, score


SKILL_ZIP = "EasyEDA_SuperBuddy_skill.zip"
# Match the enabled v1.1.0 archive and its contents separately: DEFLATE varies by runtime.
IMPORTED_ARCHIVE = "2ca687612f68defad75ea6f4c8287fd79b0bcf9d35eff4c0067b729f5aef147d"
IMPORTED_MEMBERS = "825bd2ddd3511aaef352309847a6e75652642ff2893a7e276bbffb0e3d16f118"
LINK = re.compile(r'\]\(([^)\n]+)\)|\b(?:src|href)=["\']([^"\']+)["\']')
PRIVATE = re.compile(
    rb"(?i)(?:[a-z]:[\\/](?:users|documents and settings)[\\/]|/(?:home|users)/)[^<\s\\/]+[\\/]"
    rb"|-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-|ghp_|github_pat_)[a-z0-9_-]{16,}"
    rb"|\b(?:api[_-]?key|authorization|access[_-]?token)\s*[:=]\s*['\"]?[a-z0-9._-]{16,}")


def check_source(building):
    expected = set(FILES+REPO_ONLY)
    require(len(expected)==len(FILES)+len(REPO_ONLY),"duplicate package entry")
    found = set()
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if rel.parts[0]==".git":
            continue
        require(not path.is_symlink() and path.resolve()==path,"redirected member: "+rel.as_posix())
        if path.is_dir() or (rel.parent.name=="__pycache__" and path.suffix==".pyc"):
            continue
        found.add(rel.as_posix())
    require(found==expected,"missing or unexpected public files: "+str(sorted(found^expected)))
    if (ROOT/".git").exists():
        tracked = subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().split("\0")
        require(set(tracked[:-1])==expected,"Git index differs from the public file list")
        if building:
            changes = subprocess.check_output(["git","status","--porcelain"],cwd=ROOT)
            require(not changes,"commit reviewed changes before building a release")
    for name in sorted(expected):
        path = ROOT/name
        require(path.is_file() and 0<path.stat().st_size<=2**20,"invalid source member: "+name)
        data = path.read_bytes()
        require(not PRIVATE.search(data),"review local path or credential-like data in "+name)
        if name.endswith(".svg"):
            root = ElementTree.fromstring(data)
            require(root.tag=="{http://www.w3.org/2000/svg}svg","invalid SVG: "+name)
    return len(expected)


def check_links(files):
    docs = {k:v.decode("utf8") for k,v in files.items() if k.endswith(".md")}
    anchors = {}
    for name,text in docs.items():
        headings = re.findall(r"^#{1,6} +(.+)$",text,re.M)
        anchors[name] = {re.sub(r"[^\w -]","",s.lower()).strip().replace(" ","-") for s in headings}
    count = 0
    for name,text in docs.items():
        for md,html in LINK.findall(text):
            url = urlsplit(md or html)
            if url.scheme=="https" and url.netloc:
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name),unquote(url.path))) if url.path else name
            require(not url.scheme and not url.netloc and target in files and
                    (not url.fragment or unquote(url.fragment) in anchors.get(target,set())),
                    "broken or non-local reference in "+name+": "+(md or html))
            count += 1
    return count


def check_showcase(files):
    recorded = read(ROOT/"evidence/badge.json")
    pins = read(ROOT/"examples/badge-pins.json")
    audit = recorded["offline_audit"]
    require(digest(files["examples/badge-pins.json"])==audit["input_sha256"]["intent"] and
            digest(canonical(pins))==audit["pin_map_sha256"] and len(pins)==audit["logical_pins"] and
            recorded["status"]=="HOLD" and recorded["extension"]["version"]==CONNECTOR_VERSION and
            recorded["extension"]["sha256"]==IMPORTED_ARCHIVE,
            "badge case and recorded evidence differ")
    cam = recorded["cam"]
    gerber = audit["input_sha256"]["gerber"]
    images = recorded["images"]
    require(set(images)=={"badge-"+k for k in ("control","schematic","pcb","top","bottom","usb")} and
            all(digest(files["docs/assets/cases/"+k+".png"])==v["sha256"] for k,v in images.items()) and
            all(images["badge-"+k]["source_sha256"]==gerber for k in ("top","bottom","usb")),
            "badge images or CAM source differ")
    layout = read(ROOT/"evidence/badge-layout.json")
    assembly = recorded["assembly"]
    dc_screen = recorded["dc_screen"]
    require(layout["pcb_sha256"]==recorded["saved_board"]["pcb_sha256"]==cam["pcb"]==assembly["pcb"]==dc_screen["pcb"] and
            cam["gerber"]==gerber==dc_screen["gerber"] and
            assembly["placements"]==audit["placements"]==audit["components"] and
            assembly["bom_rows"]==audit["bom_groups"] and sorted(assembly["mixed"])==audit["smd_flag_review"] and
            cam["probe"]["physical"]==audit["physical_pads"] and
            layout["groups_sha256"]==digest(canonical(read(ROOT/"examples/badge-rows.json"))) and
            (layout["lines"],layout["vias"],layout["components"])==
            (recorded["native"]["tracks"],recorded["native"]["vias"],audit["components"]),
            "saved layout and badge evidence differ")
    quote = cost.compare(read(ROOT/"examples/badge-cost.json"))
    row, = quote["options"]
    require(quote["input_sha256"]==recorded["cost"]["input_sha256"] and
            row["known_subtotal"]==recorded["cost"]["subtotal_usd"] and
            row["missing"]==recorded["cost"]["missing"] and row["batch"] is None and
            quote["eligible"]==recorded["cost"]["eligible"]==0 and
            sum(v["fitted"] for v in row["purchases"].values())==assembly["placements"]*row["built"],
            "badge price snapshot or missing costs differ")
    return len(pins)


def checked_files(building):
    count = check_source(building)
    files = payload()
    require(files.keys()==set(FILES)|{EXTENSION},"installer payload differs")
    require(files["SKILL.md"].startswith(f"---\nname: {NAME}\n".encode()),"unexpected Skill name")
    require(("## v"+VERSION).encode() in files["CHANGELOG.md"] and
            ("v"+VERSION).encode() in files["docs/assets/badges/version.svg"],"stale release version")
    with ZipFile(BytesIO(files[EXTENSION])) as z:
        members = extension()
        require(len(z.namelist())==len(members) and {k:z.read(k) for k in z.namelist()}==members,
                "extension differs from source")
        require(digest(canonical({k:digest(v) for k,v in members.items()}))==IMPORTED_MEMBERS,
                "extension contents differ from the imported version")
    profile = read(ROOT/"examples/bridge.json")
    for case in cases():
        version = freeze(case["text"],fixture(case),profile)[:10]
        card = files["docs/assets/cases/"+case["id"]+"-summary.svg"]
        require(f"v{VERSION} · {version}".encode() in card,"stale case card: "+case["id"])
    scores = {name:replay(ROOT/"evidence"/(name+".json"))["scores"] for name in ("baseline","augmented")}
    pin_count = check_showcase(files)
    proposal,views = tidy.documents(read(ROOT/"examples/layout.json"))
    require(proposal["state"]=="candidate-unverified" and files["docs/assets/layout.svg"]==views["comparison.svg"],
            "layout example and illustration differ")
    home = files["README.md"].decode()
    require("0基础经验，许愿式硬件开发" in home and all("| "+k+" |" in home for k in ROUTES),
            "check product tagline and task map")
    calibration = score(read(ROOT/"evidence/routing.json"))
    return files,dict(status="HOLD",version=VERSION,connector_version=CONNECTOR_VERSION,source_files=count,skill_files=len(files),
                      routing_models=len(calibration),recorded_case_pins=pin_count,
                      local_links=check_links(files),extension_sha256=digest(files[EXTENSION]),
                      suite_sha256=suite_id(),stored_scores=scores,inference="NOT_RUN",native_eda="NOT_RUN")


def build(dest,files):
    dest = new_output(dest)
    dest.mkdir()
    with (dest/EXTENSION).open("xb") as stream:
        stream.write(files[EXTENSION])
    # Stable ordering and timestamps. Both artifacts contain the exact extension bytes checked above.
    with ZipFile(dest/SKILL_ZIP,"x") as z:
        for key,data in sorted(files.items()):
            z.writestr(ZipInfo(NAME+"/"+key),data,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(dest/SKILL_ZIP) as z:
        require(z.namelist()==[NAME+"/"+k for k in sorted(files)] and
                all(z.read(NAME+"/"+k)==v for k,v in files.items()),"Skill archive differs from payload")
    hashes = inventory(dest)
    require(hashes.keys()=={EXTENSION,SKILL_ZIP} and hashes[EXTENSION]==digest(files[EXTENSION]),
            "unexpected output")
    return hashes


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true",help="check local sources without installing or downloading")
    mode.add_argument("--out",type=Path,help="create a fresh release directory outside the source tree")
    args = cli.parse_args()
    files,report = checked_files(bool(args.out))
    if args.out:
        report["sha256"] = build(args.out,files)
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,KeyError,BadZipFile,ElementTree.ParseError,subprocess.SubprocessError) as exc:
        sys.exit("HOLD: "+str(exc))
