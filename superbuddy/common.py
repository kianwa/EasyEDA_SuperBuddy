"""Small, strict I/O contracts shared by the agent, builder and observer."""
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parent.parent


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(rows):
    result = {}
    for k, v in rows:
        require(k not in result, "duplicate ID: " + str(k))
        result[k] = v
    return result


def number(x, lo, hi):
    require(type(x) in (float, int) and math.isfinite(x) and lo <= x <= hi, "numeric range")
    return x


def schema(obj, keys, extra=""):
    require(isinstance(obj, dict) and set(keys.split()) <= obj.keys() <= set((keys+" "+extra).split()),
            "unexpected or missing fields; expected: "+keys)
    return obj


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def parse(raw):
    def invalid(token):
        raise ValueError("invalid number " + token)
    obj = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    canonical(obj)
    return obj


def read(path, limit=2**20):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit, "invalid input file")
    return parse(path.read_bytes())


def write(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as out:
        json.dump(obj, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


def inventory(root, exclude=()):
    require(root.is_dir() and root.resolve()==root.absolute(), "missing or redirected directory")
    rows = {}
    for f in sorted(root.rglob("*")):
        require(f.resolve()==f.absolute() and not f.is_symlink(), "linked member")
        name = f.relative_to(root).as_posix()
        if f.is_file() and name not in exclude:
            require(f.stat().st_size <= 32*2**20, "oversized member")
            rows[name] = digest(f.read_bytes())
    return rows


def new_output(target):
    target = target.absolute()
    require(not os.path.lexists(target) and target.parent.is_dir(), "choose a new directory or file in an existing parent")
    target = target.resolve()
    for p in target.parents:
        require(not ((p/"SKILL.md").is_file() or p.name.upper().endswith("_HOLD")
                     or (p/"receipt.json").is_file() or any(p.glob("*.eprj3"))), "protected output tree")
    return target


def publish(target, build):
    """Use an exclusive destination and never publish a completion marker first."""
    target = new_output(target)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".superbuddy-") as tmp:
        stage = Path(tmp)
        report = build(stage)
        files = inventory(stage)
        require(files and "receipt.json" not in files, "bad handoff contents")
        target.mkdir()
        for name in files:
            dest = target/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as out:
                out.write((stage/name).read_bytes())
        require(inventory(target)==files, "publication interrupted")
        write(target/"receipt.json", dict(status="HOLD", files=files, report=report))
    return dict(report, receipt_sha256=digest((target/"receipt.json").read_bytes()))
