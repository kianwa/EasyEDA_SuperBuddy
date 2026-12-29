"""Portable project handoff journal. No network or editor access."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone


def fingerprint(root, name):
    path = root / name
    resolved = path.resolve(strict=True)
    if (Path(name).anchor or not resolved.is_relative_to(root) or resolved != path
            or resolved.is_relative_to(root / ".superbuddy") or not resolved.is_file()):
        raise ValueError("expected a regular project-relative evidence file")
    h = hashlib.sha256()
    with resolved.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def drift(root, entry):
    changed = []
    for name, expected in entry["evidence"].items():
        try:
            if fingerprint(root, name) == expected:
                continue
        except (ValueError, OSError):
            pass
        changed.append(name)
    return changed


def decode(row, project):
    entry = json.loads(row[1])
    receipt = entry.pop("receipt")
    if entry["project"] != project or entry["revision"] != row[0]:
        raise ValueError("project or revision mismatch")
    if hashlib.sha256(json.dumps(entry,sort_keys=True).encode()).hexdigest() != receipt:
        raise ValueError("checkpoint digest mismatch")
    return dict(entry,receipt=receipt)


def journal(root, project, update=None, revision=None):
    root = root.resolve(strict=True)
    folder = root / ".superbuddy"
    file = folder / "memory.sqlite3"
    if (not project.strip() or root.is_relative_to(Path(__file__).resolve().parent)
            or folder.is_symlink() or file.is_symlink() or file.resolve() != file):
        raise ValueError("use a named project outside the Skill, without redirection")
    if update:
        folder.mkdir(exist_ok=True)
    mode = "rwc" if update else "ro"
    with closing(sqlite3.connect(file.as_uri()+"?mode="+mode, uri=True)) as db, db:
        if update:
            # Serialize the head check and append across competing harnesses.
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS entries (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        row = db.execute("SELECT id,body FROM entries ORDER BY id DESC LIMIT 1").fetchone()
        last = decode(row,project) if row else None
        if update:
            parent = last["receipt"] if last else "new"
            if update.base != parent:
                raise ValueError("stale checkpoint; resume and reconcile first")
            names = set(last["evidence"] if last else ())
            for name in update.drop:
                if not update.reconcile or name not in names:
                    raise ValueError("dropping tracked evidence requires --reconcile")
                names.remove(name)
            names.update(Path(n).as_posix() for n in update.track)
            evidence = {n:fingerprint(root,n) for n in sorted(names)}
            if last and not update.reconcile and any(
                    evidence.get(n) != h for n,h in last["evidence"].items()):
                raise ValueError("evidence changed; review and give --reconcile reason")
            fields = ("harness", "goal", "constraints", "decisions", "done", "blocked", "next")
            entry = {k: getattr(update,k).strip() for k in fields}
            if not all(entry.values()):
                raise ValueError("empty checkpoint field")
            entry.update(protocol="superbuddy/memory/1", project=project, parent=parent,
                         revision=last["revision"]+1 if last else 1, status="HOLD",
                         time=datetime.now(timezone.utc).isoformat(), reconcile=update.reconcile,
                         evidence=evidence)
            entry["receipt"] = hashlib.sha256(json.dumps(entry,sort_keys=True).encode()).hexdigest()
            db.execute("INSERT INTO entries VALUES (?,?)",(entry["revision"],json.dumps(entry)))
        elif revision is not None:
            item = db.execute("SELECT id,body FROM entries WHERE id=?", (revision,)).fetchone()
            if not item:
                raise ValueError("unknown revision")
            entry = decode(item,project)
        else:
            entry = last
        if not entry:
            raise ValueError("no checkpoint")
        return entry


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action",required=True)
    save = sub.add_parser("save")
    resume = sub.add_parser("resume")
    for cmd in (save,resume):
        cmd.add_argument("root",type=Path)
        cmd.add_argument("--project",required=True)
    for key in ("base","harness","goal","constraints","decisions","done","blocked","next"):
        save.add_argument("--"+key,required=True)
    for key in ("track","drop"):
        save.add_argument("--"+key,action="append",default=[])
    save.add_argument("--reconcile",type=str.strip)
    resume.add_argument("--revision",type=int)
    resume.add_argument("--markdown",action="store_true")
    args = cli.parse_args()
    entry = journal(args.root,args.project,args if args.action=="save" else None,
                    getattr(args,"revision",None))
    entry["changed_or_missing"] = drift(args.root.resolve(),entry)
    if getattr(args,"markdown",False):
        print("# SuperBuddy / HOLD\n")
        for key,value in entry.items():
            print(f"- {key}: {json.dumps(value,ensure_ascii=False)}")
    else:
        print(json.dumps(entry,ensure_ascii=False,indent=2))
    return 1 if entry["changed_or_missing"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, sqlite3.Error, KeyError) as exc:
        sys.exit("HOLD: "+str(exc))
