"""Local capability probing and content-pinned optional dependencies."""
import ctypes
import io
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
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


def cache():
    return Path(os.environ.get("SUPERBUDDY_CACHE", Path.home()/".cache"/"easyeda-superbuddy")).resolve()


def resource(key, fetch=False):
    url, expected = RESOURCES[key]
    name = "eprj3-"+BUILDER+".zip" if key=="builder" else WHEEL
    path = cache()/name
    if fetch and not os.path.lexists(path):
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
            return int(subprocess.check_output(["/usr/sbin/sysctl","-n","hw.memsize"], timeout=3))//2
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


def node():
    exe = shutil.which("node")
    if exe:
        with tempfile.TemporaryDirectory() as tmp:
            text = subprocess.check_output([exe, "--version"], cwd=tmp, timeout=5,
                                           env=isolated(tmp)).decode().strip()
        if text.startswith("v") and int(text[1:].split(".")[0])>=26:
            return exe
    return None


def isolated(folder):
    return {**{k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","SYSTEMDRIVE","WINDIR","LANG")},
            **{k:str(folder) for k in ("HOME","USERPROFILE","TMP","TEMP","LOCALAPPDATA","APPDATA")},
            "EPRJ3_DETERMINISTIC":"1"}


def doctor():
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
    return dict(status="HOLD", os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                budget=budget(available_bytes(), os.cpu_count() or 1), resources=resources,
                node26=runner, editable_ready=runner and resources["builder"]=="verified",
                easyeda_on_path=bool(shutil.which("easyeda")), eda_window="NOT_RUN", model="host or explicit",
                automatic_actions=["local analysis only"])
