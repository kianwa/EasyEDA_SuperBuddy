"""Local capability probing and content-pinned optional dependencies."""
import ctypes
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

from .common import digest, inventory, require


BUILDER = "594be6ebd1febc3001fd3aa3787eba7ffbd37b47"
TREE = "cc5424eebe1733a3c617316adb2b1ec74351479f03d1fb529c49de0a66c6caa3"
WHEEL = "websockets-16.0-py3-none-any.whl"
RESOURCES = {
    "builder": ("https://codeload.github.com/easyeda/easyeda-eprj3-skill/zip/"+BUILDER,
                "cd51531e8e4a840c342bd0e4476c1e9ad41609f1cb59cbfa1bc9731a838d8e26"),
    "link": ("https://files.pythonhosted.org/packages/6f/28/258ebab549c2bf3e64d2b0217b973467394a9cea8c42f70418ca2c5d0d2e/"+WHEEL,
             "1637db62fad1dc833276dded54215f2c7fa46912301a24bd94d45d46a011ceec"),
}
NODE_VERSION = "26.13.1"
ARCHIVES = {
    "win-x64.zip":"e2edda75bfb089654705cf65a13b58933bfd5f57148e8ebda916f58a2474f1f7",
    "win-arm64.zip":"181ebe431b90787113a9e4fc80d38ce86d37888a353a0386de44d2872e48cb97",
    "linux-x64.tar.xz":"5c063e46bab0fbc1c17cc445d7ff129cbdcd0471be6ed83b6ab864f8143bc864",
    "linux-arm64.tar.xz":"89e1853138db51e8b82d3e98ba9c0d3f2956a28e5e55ea1b7e12d25aae92d5dd",
    "darwin-x64.tar.gz":"82bb96078a24ca50b9c9a38f2379e6be6d87171fcd400fc14c8934b3bce96e2f",
    "darwin-arm64.tar.gz":"aec2514ea1ceb2ba52455e9ec65986f6749a06dd759e5db2a72e6889668c9735",
}


def cache():
    path = Path(os.path.abspath(Path(os.environ.get("SUPERBUDDY_CACHE", Path.home()/".cache"/"easyeda-superbuddy")).expanduser()))
    require(path.resolve()==path and not path.is_symlink(),"redirected cache")
    return path


def resource(key, fetch=False, source=None):
    url, expected = RESOURCES[key]
    name = "eprj3-"+BUILDER+".zip" if key=="builder" else WHEEL
    path = cache()/name
    if (fetch or source) and not os.path.lexists(path):
        if source:
            with (source/name).open("rb") as src:
                data = src.read(4*2**20)
        else:
            with urlopen(url, timeout=25) as response:
                data = response.read(4*2**20)
        require(digest(data)==expected, "download digest mismatch: "+key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 4*2**20
            and digest(path.read_bytes())==expected, "NOT_RUN: missing/unverified "+key)
    return path


def stage_builder(dest):
    data = resource("builder").read_bytes()
    require(digest(data)==RESOURCES["builder"][1], "builder changed")
    with ZipFile(io.BytesIO(data)) as src:
        for member in src.infolist():
            parts = member.filename.split("/")[1:]
            if member.is_dir() or not parts or parts[0] not in ("scripts", "templates"):
                continue
            path = dest.joinpath(*parts)
            require(path.resolve().is_relative_to(dest), "invalid builder path")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(src.read(member))
    items = inventory(dest)
    manifest = "".join(f"{h}  {k}\n" for k,h in sorted(items.items()))
    require(digest(manifest.encode())==TREE, "builder content mismatch")


def available_bytes():
    try:
        if sys.platform=="win32":
            status = (ctypes.c_uint64 * 8)()
            status[0] = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status[2]
        if sys.platform=="darwin":
            text = subprocess.check_output(["/usr/bin/vm_stat"],timeout=3).decode()
            size = re.search(r"page size of (\d+) bytes",text)
            pages = re.findall(r"Pages (?:free|inactive):\s+(\d+)",text)
            if size and pages:
                return sum(map(int,pages))*int(size[1])
        if sys.platform.startswith("linux"):
            line = next(l for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
            ram = int(line.split()[1])*1024
            cg = Path("/sys/fs/cgroup")
            if (cg/"memory.max").exists():
                cap = (cg/"memory.max").read_text().strip()
                if cap.isdigit():
                    ram = min(ram,max(0,int(cap)-int((cg/"memory.current").read_text())))
            return ram
    except (OSError, StopIteration, ValueError, subprocess.SubprocessError):
        pass
    return None


def budget(mem, cpus):
    mib = (mem//2**20) if mem is not None else None
    light = mib is None or mib<2048 or cpus<4
    return dict(profile="lean" if light else "normal", available_mib=mib,
                threads=max(1,min(2 if light else 6,cpus-1)),
                context=1024 if light else 2048, summary_items=3 if light else 8,
                inference="host-only" if mib is None or mib<1024 else "local-optional")


def archive_name(system,arch):
    host = {"Windows":"win","Darwin":"darwin","Linux":"linux"}.get(system)
    cpu = {"amd64":"x64","x86_64":"x64","arm64":"arm64","aarch64":"arm64"}.get(arch.lower())
    suffix = {"win":"zip","darwin":"tar.gz","linux":"tar.xz"}.get(host)
    name = f"{host}-{cpu}.{suffix}"
    return name if name in ARCHIVES else None


def portable(fetch=False):
    """Only an expressly requested official archive may supply a private runtime."""
    key = archive_name(platform.system(),platform.machine())
    if not key:
        return None
    name = f"node-v{NODE_VERSION}-{key}"
    archive = cache()/name
    if not os.path.lexists(archive):
        if not fetch:
            return None
        with urlopen(f"https://nodejs.org/dist/v{NODE_VERSION}/{name}",timeout=90) as stream:
            data = stream.read(128*2**20)
        require(digest(data)==ARCHIVES[key],"node archive digest mismatch")
        archive.parent.mkdir(parents=True,exist_ok=True)
        with archive.open("xb") as out:
            out.write(data)
    require(not archive.is_symlink() and archive.stat().st_size<128*2**20,"invalid node archive")
    data = archive.read_bytes()
    require(digest(data)==ARCHIVES[key],"private Node archive changed")
    prefix = name.rsplit(".tar.",1)[0].removesuffix(".zip")
    if name.endswith(".zip"):
        with ZipFile(io.BytesIO(data)) as z:
            binary = z.read(prefix+"/node.exe")
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            binary = tar.extractfile(prefix+"/bin/node").read()
    dest = cache()/prefix/("node.exe" if os.name=="nt" else "node")
    if fetch and not os.path.lexists(dest):
        dest.parent.mkdir(exist_ok=True)
        require(dest.parent.resolve()==dest.parent,"redirected private runtime")
        with dest.open("xb") as f:
            f.write(binary)
        dest.chmod(0o700)
    require(dest.resolve()==dest and dest.is_file() and digest(dest.read_bytes())==digest(binary),
            "private runtime incomplete or changed")
    return str(dest)


def node():
    exe = shutil.which("node")
    if exe:
        with tempfile.TemporaryDirectory() as tmp:
            text = subprocess.check_output([exe, "--version"], cwd=tmp, timeout=5,
                                           env=isolated(tmp)).decode().strip()
        if re.fullmatch(r"v\d+\.\d+\.\d+",text) and int(text[1:].split(".")[0])>=26:
            return exe
    return portable()


def isolated(folder):
    # Use the upstream normal ID generator. Its golden-test mode has produced duplicate ATTR IDs.
    return {**{k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","SYSTEMDRIVE","WINDIR","LANG")},
            **{k:str(folder) for k in ("HOME","USERPROFILE","TMP","TEMP","LOCALAPPDATA","APPDATA")}}


def health_summary(data):
    raw = data.get("found",{})
    if isinstance(raw,dict):
        raw = raw.get("raw",raw)
    if not isinstance(raw,dict) or raw.get("service")!="easyeda-agent" or raw.get("status")!="ok":
        return dict(status="HOLD",reason="daemon or format")
    windows = raw.get("windows")
    if not isinstance(windows,list):
        return dict(status="HOLD",reason="missing window list")
    return dict(status="HOLD",windows=len(windows),daemon=raw.get("version"),
                connectors=sorted({str(w.get("connectorVersion","unknown")) for w in windows}),
                host_versions=sorted({str(w.get("easyedaVersion","unknown")) for w in windows}),
                reason="verify target manually" if len(windows)==1 else "no unique window")


def doctor(eda=False):
    resources = {}
    for k in RESOURCES:
        try:
            resource(k)
            resources[k] = "verified"
        except (OSError, ValueError):
            resources[k] = "NOT_RUN"
    try:
        runner = bool(node())
    except (OSError, ValueError, subprocess.SubprocessError):
        runner = False
    health = "NOT_RUN"
    if eda:
        try:
            r = subprocess.run(["easyeda","health"],capture_output=True,timeout=15,check=True)
            health = health_summary(json.loads(r.stdout))
        except (ValueError,OSError,subprocess.SubprocessError,AttributeError,TypeError):
            health = dict(status="HOLD",reason="health unavailable")
    cpu = getattr(os,"process_cpu_count",os.cpu_count)() or 1
    return dict(status="HOLD", os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                budget=budget(available_bytes(),cpu), resources=resources, cpu=cpu,
                node26=runner, editable_ready=runner and resources["builder"]=="verified",
                project_plan=True,editable_scope="offline regression fixture only",
                easyeda_on_path=bool(shutil.which("easyeda")), lceda_pro_on_path=bool(shutil.which("lceda-pro")),
                eda_window=health,
                tools={k:bool(shutil.which(k)) for k in ("kicad-cli","ngspice","rustc","lceda-layout","llama-completion")},
                libraries={k:bool(importlib.util.find_spec(k)) for k in ("numpy","scipy","shapely","pdfplumber")},
                mcp="NOT_RUN: host managed", writes="disabled", model_inference="NOT_RUN",
                adapters=["host JSON","ChatML / llama-completion"], cache_writable=os.access(cache(),os.W_OK),
                automatic_actions=["local analysis only"])
