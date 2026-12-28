"""One-shot, user-paired readback. No listener unless `listen` is explicitly run."""
import asyncio
from contextlib import contextmanager
import json
import re
import secrets
import sys
import zipfile

from . import CONNECTOR_VERSION
from .common import ROOT, number, parse, require, schema
from .runtime import resource


RAILS = {"VLOAD","PGND","GND","AGND","DGND","VCC","VDD","VBUS","VIN","VOUT",
         "1V8","3V3","3.3V","5V","12V","24V","+3V3","+5V","+12V","+24V"}


def extension():
    src = ROOT/"connector"
    manifest = (src/"extension.json").read_bytes()
    info = parse(manifest)
    script = (src/"index.js").read_bytes()
    require(info["version"]==CONNECTOR_VERSION and info["name"]=="easyeda-superbuddy" and
            info["displayName"]=="EasyEDA_SuperBuddy" and re.fullmatch(r"[a-z0-9]{32}",info["uuid"]),
            "extension identity")
    require(set(info["headerMenus"])=={"pcb","sch","home"} and b"var edaEsbuildExportName" in script,
            "extension entry")
    require(info["entry"]=="./dist/index" and info["images"]["logo"]=="./images/logo.png" and
            info["engines"]["eda"]=="^4.1.60","extension paths or editor range changed")
    return {"extension.json":manifest,"dist/index.js":script,"images/logo.png":(src/"logo.png").read_bytes(),
            "LICENSE":(ROOT/"LICENSE").read_bytes()}


def pack(path):
    payload = extension()
    if not path.exists():
        with zipfile.ZipFile(path,"x") as z:
            for key,data in sorted(payload.items()):
                z.writestr(zipfile.ZipInfo(key),data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(path) as z:
        require(not path.is_symlink() and z.testzip() is None and len(z.namelist())==len(payload)
                and {k:z.read(k) for k in z.namelist()}==payload, "extension archive changed")


def observe(obj, project, doc, kind):
    schema(obj,"type status target components nets known paths drc")
    target = schema(obj["target"],"project doc kind version tab")
    require(all(re.fullmatch("[a-zA-Z0-9_-]{4,96}",v) for v in (project,doc)) and
            obj["type"]=="observation" and obj["status"]=="HOLD" and kind in ("sch","pcb") and
            (target["project"], target["doc"], target["kind"])==(project, doc, kind) and
            isinstance(target["tab"],str) and target["tab"].strip(), "wrong target")
    match = re.fullmatch(r"4\.(\d+)\.(\d+)",target["version"])
    require(match and tuple(map(int,match.groups()))>=(1,60), "unsupported editor")
    require(type(obj["drc"]) is bool and all(type(obj[k]) is int and 0<obj[k]<10**7
            for k in ("components","nets")), "incomplete observation")
    known = obj["known"]
    require(type(known) is list and set(known)<=RAILS and len(known)==len(set(known))<=obj["nets"],
            "invalid net evidence")
    expected = set(known) if kind=="pcb" else set()
    require(type(obj["paths"]) is list and len(obj["paths"])==len(expected), "missing paths")
    findings = [] if obj["drc"] else ["NATIVE_CHECK_FAILED"]
    if not known:
        findings.append("NO_RECOGNIZED_RAIL")
    for p in obj["paths"]:
        schema(p,"net segments min_mil vias")
        require(p["net"] in expected and all(type(p[k]) is int and 0<=p[k]<10**6
                for k in ("segments","vias")), "invalid path counts")
        expected.remove(p["net"])
        if p["segments"]:
            number(p["min_mil"],0.001,10**5)
        else:
            require(p["min_mil"] is None, "missing segments")
            findings.append("NO_LINE_EVIDENCE_"+p["net"])
    return dict(status="HOLD", scope="observed fields only; NOT persistence, fill or DFM",
                observation=obj, findings=findings)


@contextmanager
def sockets():
    # Zipimport a fixed pure-Python wheel without altering the machine's Python installation.
    path = str(resource("link"))
    sys.path.insert(0,path)
    try:
        from websockets.asyncio.server import serve
        from websockets.asyncio.client import connect
        yield serve,connect
    finally:
        sys.path.remove(path)


async def listen(project,doc,kind,*,announce=print,timeout=120):
    require(all(re.fullmatch("[a-zA-Z0-9_-]{4,96}",v) for v in (project,doc)) and
            kind in ("sch","pcb"), "explicit project and document IDs required")
    code = f"{secrets.randbelow(10**8):08d}"
    result = asyncio.get_running_loop().create_future()
    claimed = False

    async def handler(ws):
        nonlocal claimed
        if ws.request.path!="/superbuddy" or claimed:
            await ws.close(1008)
            return
        paired = False
        try:
            hello = parse(await asyncio.wait_for(ws.recv(),timeout=5))
            if claimed or hello!={"type":"pair","code":code}:
                await ws.close(1008)
                return
            paired = claimed = True
            await ws.send(json.dumps(dict(type="match",project=project,doc=doc,kind=kind)))
            response = observe(parse(await asyncio.wait_for(ws.recv(),timeout=min(timeout,88))),project,doc,kind)
            await ws.send('{"type":"received"}')
            if not result.done():
                result.set_result(response)
        except Exception:
            if paired and not result.done():
                result.set_exception(ValueError("incomplete or mismatched observation"))
            await ws.close(1008)

    with sockets() as (serve,_):
        async with serve(handler,"127.0.0.1",49683,compression=None,max_size=8192,close_timeout=2,
                         origins=[None,"null","https://pro.lceda.cn","https://pro.easyeda.com","file://"]):
            announce(code)
            return await asyncio.wait_for(result,timeout=timeout)
