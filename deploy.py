#!/usr/bin/env python3
"""Install, upgrade or retire a local EasyEDA_SuperBuddy skill. Other skills are never touched."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

from superbuddy import VERSION
from superbuddy.bridge import pack
from superbuddy.common import ROOT, canonical, digest, read, require, write
from superbuddy.runtime import RESOURCES, cache, doctor, node, portable, resource


NAME = "easyeda-superbuddy"
EXTENSION = "EasyEDA_SuperBuddy.eext"
FILES = (
    "rust/Cargo.toml", "rust/Cargo.lock", "rust/pad.rs", "tests/test_pad.py",
    "docs/tasks.md", "taskboard.py", "tests/test_taskboard.py",
    "docs/contribution-tasks.md", "docs/contribution-flow.md",
    "CONTRIBUTING.md", "docs/roadmap.md",
    "official_cli.py", "docs/official-cli.md", "tests/test_official_cli.py",
    "memory.py", "docs/memory.md", "tests/test_memory.py",
    "LICENSE", "README.md", "SKILL.md", "CHANGELOG.md", "buddy.py", "deploy.py",
    "connector/extension.json", "connector/index.js", "connector/logo.png",
    "docs/README.md", "docs/quick-start.md", "docs/showcase.md", "docs/FEATURES.md", "docs/review.md",
    "docs/acceptance.md", "docs/workflow.md", "docs/models.md", "docs/submission.md", "docs/sources.md",
    "docs/assets/logo.svg", "docs/assets/logo.png", "docs/assets/store-banner.jpg",
    "docs/assets/framework.svg", "docs/assets/distribution.png", "docs/regression.md",
    "docs/assets/badges/version.svg", "docs/assets/badges/license.svg", "docs/assets/badges/python.svg",
    "docs/assets/badges/easyeda.svg", "docs/assets/badges/track.svg",
    "docs/assets/cases/normal-summary.svg", "docs/assets/cases/overload-summary.svg", "docs/assets/cases/missing-summary.svg",
    "docs/assets/cases/eco-summary.svg", "docs/assets/cases/cn-summary.svg", "docs/assets/cases/scope-summary.svg",
    "docs/assets/cases/normal-board.svg", "docs/assets/cases/normal-power.svg", "docs/assets/cases/eco-board.svg",
    "docs/assets/cases/eco-power.svg", "docs/assets/cases/overload-power.svg",
    "examples/bridge.json", "examples/cases.json", "examples/host.json", "examples/reviewed.json",
    "evidence/baseline.json", "evidence/augmented.json", "evidence/routing.json", "examples/routes.json",
    "superbuddy/intake.py", "superbuddy/routing.py", "tests/test_intake.py",
    "superbuddy/dc.py", "superbuddy/delivery.py", "examples/distribution.json", "tests/test_checks.py",
    "superbuddy/cost.py", "examples/cost.json", "tests/test_cost.py", "docs/cost.md",
    "superbuddy/layout.py", "superbuddy/tidy.py", "superbuddy/tidy_view.py", "tests/test_layout.py",
    "docs/layout.md", "docs/assets/layout.svg", "examples/layout.json", "examples/badge-rows.json",
    "evidence/badge-layout.json",
    "examples/badge-pins.json", "evidence/badge.json", "docs/assets/cases/badge-control.png",
    "docs/assets/cases/badge-schematic.png", "docs/assets/cases/badge-pcb.png",
    "docs/assets/cases/badge-top.png", "docs/assets/cases/badge-bottom.png", "docs/assets/cases/badge-usb.png",
    "examples/badge-cost.json", "docs/first-article.md",
    "superbuddy/__init__.py", "superbuddy/bridge.py", "superbuddy/common.py", "superbuddy/evaluation.py",
    "superbuddy/explain.py", "superbuddy/firmware.py", "superbuddy/flow.py", "superbuddy/handoff.py",
    "superbuddy/intent.py", "superbuddy/models.py", "superbuddy/picture.py", "superbuddy/power.py",
    "superbuddy/project.py", "superbuddy/runtime.py",
    "tests/connector.cjs", "tests/test_design.py", "tests/test_flow.py", "tests/test_models.py",
    "tests/test_runtime.py", "tests/test_deploy.py", "tests/test_product.py",
)
# Maintainer tools and the GitHub social preview are not runtime inputs.
REPO_ONLY = ("scripts/contribute.py", ".github/workflows/contribution.yml",
             ".gitattributes", ".gitignore", "AGENTS.md", "scripts/brand.py", "scripts/pack-skill.py",
             "docs/assets/social-preview.png")


def hosts():
    home = Path.home()
    devin = (Path(os.environ.get("APPDATA", home/"AppData/Roaming"))/"devin" if os.name=="nt"
             else Path(os.environ.get("XDG_CONFIG_HOME",home/".config"))/"devin")
    return {"devin":devin/"skills","claude":home/".claude/skills","codex":home/".codex/skills",
            "agents":home/".agents/skills"}


def destinations(selected=None,explicit=None):
    if explicit:
        return {"custom":explicit.expanduser().absolute()/NAME}
    paths = hosts()
    selected = selected or [k for k,path in paths.items() if path.is_dir() or path.parent.is_dir()] or ["agents"]
    return {k:paths[k]/NAME for k in selected}


def payload():
    files = {}
    for name in FILES:
        path = ROOT/name
        require(path.is_file() and path.resolve()==path and 0<path.stat().st_size<=2**20,
                "missing, linked or invalid package member: "+name)
        files[name] = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        ext = Path(folder)/EXTENSION
        pack(ext)
        files[EXTENSION] = ext.read_bytes()
    return files


def manifest(files):
    hashes = {k:digest(v) for k,v in sorted(files.items())}
    return dict(product="EasyEDA_SuperBuddy",version=VERSION,files=hashes,sha256=digest(canonical(hashes)))


def matches(dest,expected):
    require(dest.is_dir() and dest.resolve()==dest.absolute() and not dest.is_symlink(), "redirected skill")
    files = {}
    for path in dest.rglob("*"):
        require(not path.is_symlink() and path.resolve()==path.absolute(),"linked member")
        if not path.is_file() or "__pycache__" in path.relative_to(dest).parts:
            continue
        key = path.relative_to(dest).as_posix()
        if key!="installed.json":
            require(key in expected["files"] and path.stat().st_size<=2**20,"unexpected member: "+key)
            files[key] = digest(path.read_bytes())
    actual = read(dest/"installed.json")
    require(actual.get("product")=="EasyEDA_SuperBuddy" and type(actual.get("version")) is str and
            re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",actual["version"]) and
            actual.get("sha256")==digest(canonical(actual.get("files"))),"invalid installation manifest")
    conflict = "different or incomplete skill; use --upgrade for an unmodified older version, or a new --skills-dir"
    require(actual["version"]==expected["version"],conflict)
    # Different zlib builds may compress identical payloads differently. Verify both the
    # original archive digest and its members, not the compressor's choice of bytes.
    if EXTENSION in files and files[EXTENSION]!=expected["files"][EXTENSION]:
        pack(dest/EXTENSION)
        hashes = dict(expected["files"])
        hashes[EXTENSION] = files[EXTENSION]
        expected = dict(expected,files=hashes,sha256=digest(canonical(hashes)))
    require(files==expected["files"] and actual==expected,conflict)


def retirement(dest,upgrade=False):
    """Preflight every selected client, including its backup location, before the first move."""
    old = read(dest/"installed.json")
    matches(dest,old)
    if upgrade:
        require(tuple(map(int,old["version"].split(".")))<tuple(map(int,VERSION.split("."))),
                "not an older version; preserve this installation and choose a new --skills-dir")
    backup = cache()/"backups"/f"{old['version']}-{old['sha256'][:12]}-{digest(str(dest).encode())[:8]}"
    require(backup.resolve()==backup.absolute() and not backup.is_relative_to(dest),
            "redirected or nested backup directory")
    require(not os.path.lexists(backup),"backup already exists, move it away first: "+str(backup))
    parent = next(p for p in backup.parents if p.exists())
    require(parent.is_dir() and parent.stat().st_dev==dest.stat().st_dev,
            "choose a backup cache on the installation volume")
    return old,backup


def retire(dest):
    """Rename rather than copy/delete across volumes. The old tree remains intact."""
    old,backup = retirement(dest)
    backup.parent.mkdir(parents=True,exist_ok=True)
    dest.rename(backup)
    matches(backup,old)
    return old["version"],backup


def install(dest,files,check=False):
    expected = manifest(files)
    if check or os.path.lexists(dest):
        matches(dest,expected)
        return "verified"
    require(dest.name==NAME and dest.parent.resolve()==dest.parent.absolute(),"invalid or redirected skills root")
    dest.mkdir(parents=True)
    for k,data in files.items():
        target = dest/k
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    write(dest/"installed.json",expected)
    matches(dest,expected)
    return "installed"


def prepare(options):
    events = {}
    for key in RESOURCES:
        if options.fetch:
            print("按固定散列准备可选依赖:",RESOURCES[key][0],file=sys.stderr)
        try:
            resource(key,options.fetch,options.resources)
            events[key] = "verified"
        except (ValueError,OSError) as exc:
            events[key] = "NOT_RUN: "+str(exc).removeprefix("NOT_RUN: ")
    if options.with_node and not node():
        print("仅在用户缓存准备官方 Node 26.13.1，不更换系统运行时。",file=sys.stderr)
        try:
            events["private_node"] = "verified" if portable(True) else "UNSUPPORTED"
        except (ValueError,OSError,zipfile.BadZipFile) as exc:
            events["private_node"] = "NOT_RUN: "+str(exc)
    return events


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    dest = cli.add_mutually_exclusive_group()
    dest.add_argument("--host",choices=hosts(),action="append",help="target client (repeatable); default: detected")
    dest.add_argument("--skills-dir",type=Path,help="alternate skills parent, not a project directory")
    deps = cli.add_mutually_exclusive_group()
    deps.add_argument("--offline",action="store_true",help="default; no downloads")
    deps.add_argument("--fetch",action="store_true",help="download missing pinned project builder and loopback transport")
    deps.add_argument("--resources",type=Path,help="offline source directory for verified archives")
    cli.add_argument("--with-node",action="store_true",help="with --fetch only: download missing private Node runtime")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--check",action="store_true",help="verify an existing installation without installing")
    mode.add_argument("--upgrade",action="store_true",help="move an unmodified earlier version to the backup folder, then install")
    mode.add_argument("--uninstall",action="store_true",help="move unmodified installations to the backup folder; nothing is deleted")
    a = cli.parse_args()
    if sys.version_info<(3,10) or (a.with_node and not a.fetch) or ((a.check or a.uninstall) and (a.fetch or a.resources)):
        cli.error("Python >=3.10; --with-node needs --fetch; --check and --uninstall are offline")
    paths = destinations(a.host,a.skills_dir)
    if a.uninstall:
        found = {k:p for k,p in paths.items() if os.path.lexists(p)}
        for p in found.values():
            retirement(p)
        moved = {k:dict(zip(("version","backup"),map(str,retire(p)))) for k,p in found.items()}
        print(json.dumps(dict(status="HOLD",removed=moved,absent=sorted(set(paths)-set(found)),
                              next="备份目录可自行删除；缓存里的构建依赖不会自动清理。"),ensure_ascii=False,indent=2))
        return
    files = payload()
    # Reject conflicts on all clients before the first write or network request.
    stale = []
    for key,p in paths.items():
        if a.check or os.path.lexists(p):
            try:
                matches(p,manifest(files))
            except ValueError:
                if not (a.upgrade and (p/"installed.json").is_file()):
                    raise
                retirement(p,upgrade=True)
                stale.append(key)
        else:
            require(p.parent.resolve()==p.parent.absolute(),"redirected target: "+str(p))
    dependencies = {} if a.check else prepare(a)
    installed = {}
    for key,p in paths.items():
        previous = retire(p) if key in stale else None
        state = install(p,files,a.check)
        tested = subprocess.run([sys.executable,"-E","-s","-B","-X","utf8",p/"buddy.py","selfcheck"],
                                cwd=p,timeout=45,capture_output=True)
        require(not tested.returncode and json.loads(tested.stdout)["fixtures"]=="PASS","selfcheck failed: "+str(p))
        installed[key] = dict(state=state,path=str(p),selfcheck="PASS",installed_sha256=read(p/"installed.json")["sha256"])
        if previous:
            installed[key].update(state="upgraded",replaced=previous[0],backup=str(previous[1]))
    info = doctor()
    print(json.dumps(dict(status="HOLD",version=VERSION,clients=installed,dependencies=dependencies,
                          manifest_sha256=manifest(files)["sha256"],connector=str(next(iter(paths.values()))/EXTENSION),
                          editable_ready=info["editable_ready"],editable_scope=info["editable_scope"],
                          eda="NOT_RUN",inference="NOT_RUN",
                          next="重新加载技能，从项目需求开始。扩展未导入，未修改任何 EDA 工程。"),
                     ensure_ascii=False,indent=2))


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf8")
    try:
        main()
    except (OSError,ValueError,KeyError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
        sys.exit("HOLD: "+str(exc))
