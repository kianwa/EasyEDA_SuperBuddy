"""Validate an exact Git tree or inspect the upstream PR queue. No network writes."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


REPO = "kianwa/EasyEDA_SuperBuddy"
PROTOCOL = "superbuddy/contribution/1"
CHECKS = ["diff", "python", "connector", "package"]
PYTHON = [sys.executable, "-B", "-X", "utf8"]
SUITE = """
import unittest, json, sys
loader = unittest.defaultTestLoader
suite = (unittest.TestSuite(loader.discover('tests', pattern=name) for name in sys.argv[1:])
         if len(sys.argv)>1 else loader.discover('tests'))
def ids(group):
    for test in group:
        if isinstance(test, unittest.TestSuite):
            yield from ids(test)
        else:
            yield test.id()
names = sorted(ids(suite))
result = unittest.TextTestRunner().run(suite)
if not result.wasSuccessful() or result.skipped or result.testsRun < 73:
    raise SystemExit('Incomplete test suite')
print(json.dumps(names))
"""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def output(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, timeout=300).decode("utf8").strip()


def git(*args):
    return output("git", *args)


def verify(tree, base):
    git("diff", "--check", base, tree)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / "source"
        root.mkdir()
        # Materialize Git blobs, not working files, checkout filters or untracked data.
        for row in git("ls-tree", "-rz", tree).split("\0")[:-1]:
            meta, name = row.split("\t", 1)
            mode, kind, oid = meta.split()
            require(mode in ("100644", "100755") and kind == "blob", "unsupported Git entry")
            path = root / name
            require(path.resolve().is_relative_to(root) and ".git" not in path.parts, "invalid path")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as dest:
                subprocess.run(["git", "cat-file", "blob", oid], stdout=dest, check=True)
        current = json.loads(output(*PYTHON, "-c", SUITE, cwd=root))
        output("node", "tests/connector.cjs", cwd=root)
        report = json.loads(output(*PYTHON, "scripts/pack-skill.py", "--out",
                                   str(root.parent / "build"), cwd=root))
        require(report["status"] == "HOLD" and report["local_links"] > 0, "invalid package report")
        # Replay the parent's tests unchanged against the candidate implementation.
        modules = []
        for name in git("ls-tree","-r","--name-only",base,"--","tests").splitlines():
            target = root / name
            if target.match("test_*.py"):
                modules.append(target.name)
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(subprocess.check_output(["git","show",base+":"+name]))
        require(modules, "missing baseline tests")
        previous = json.loads(output(*PYTHON,"-c",SUITE,*modules,cwd=root))
        output("node","tests/connector.cjs",cwd=root)
        lost = set(previous)-set(current)
        require(not lost, "removed regression tests: "+str(sorted(lost)))
        return len(current),len(previous)


def gate(args):
    head = git("rev-parse", "HEAD")
    review = args.action == "review"
    if not review:
        require(git("branch", "--show-current").startswith("contrib/"), "use a contrib/ branch")
    tree = git("rev-parse", "HEAD^{tree}") if review else git("write-tree")
    require(review or tree != git("rev-parse", "HEAD^{tree}"), "nothing staged")
    base = git("rev-parse", args.base or "HEAD^") if review else head
    count, retained = verify(tree, base)
    require(git("rev-parse", "HEAD") == head, "HEAD changed")
    if not review:
        require(git("write-tree") == tree, "staged files changed")
    if args.action == "commit":
        subprocess.run(["git","commit","-m",args.message],check=True,stdout=sys.stderr)
        head = git("rev-parse","HEAD")
        require(git("rev-parse","HEAD^{tree}") == tree, "commit differs; do not push")
    return dict(protocol=PROTOCOL, commit=None if args.action=="check" else head,
                tree=tree, checks=CHECKS, tests=count, baseline=base, retained=retained, status="OFFLINE_PASS")


def api(endpoint):
    return json.loads(output("gh","api","repos/"+REPO+"/"+endpoint))


def inspect_pr(number):
    pr = api(f"pulls/{number}")
    sha = pr["head"]["sha"]
    tree = api("git/commits/"+sha)["tree"]["sha"]
    reasons = []
    receipts = []
    for line in (pr["body"] or "").splitlines():
        if PROTOCOL not in line:
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item,dict) and item.get("protocol") == PROTOCOL:
            receipts.append(item)
    if len(receipts)!=1 or not all(receipts[0].get(k)==v for k,v in
            dict(commit=sha,tree=tree,status="OFFLINE_PASS",checks=CHECKS).items()):
        reasons.append("缺少唯一匹配当前提交的离线收据")
    if pr["draft"] or pr["base"]["ref"]!="main" or pr["mergeable"] is not True:
        reasons.append("草稿、目标分支或可合并状态待确认")
    runs = api("actions/workflows/contribution.yml/runs?event=pull_request&head_sha="+sha)
    candidates = [r for r in runs["workflow_runs"] if r["head_sha"]==sha and
                  r["head_repository"] and pr["head"]["repo"] and
                  r["head_repository"]["id"]==pr["head"]["repo"]["id"]]
    latest = max(candidates,key=lambda r:r["id"],default=None)
    if not latest or latest["conclusion"]!="success":
        reasons.append("对应版本的 GitHub 验证未通过或未完成")
    if api(f"pulls/{number}")["head"]["sha"]!=sha:
        reasons.append("审查期间提交发生变化")
    return dict(pr=number,head=sha,tree=tree,base=pr["base"]["sha"],
                status="BLOCKED" if reasons else "NEEDS_AI_REVIEW",reasons=reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action",required=True)
    sub.add_parser("check")
    sub.add_parser("commit").add_argument("--message",required=True)
    sub.add_parser("review").add_argument("--base",type=str)
    sub.add_parser("inbox")
    args = parser.parse_args()
    if args.action=="inbox":
        page = 1
        while True:
            prs = api(f"pulls?state=open&base=main&per_page=100&page={page}")
            for pr in prs:
                try:
                    print(json.dumps(inspect_pr(pr["number"]),ensure_ascii=False))
                except (ValueError, KeyError, TypeError, subprocess.SubprocessError):
                    print(json.dumps(dict(pr=pr["number"],status="BLOCKED",reason="API_UNAVAILABLE")))
            if len(prs)<100:
                break
            page += 1
    else:
        if args.action=="review" and args.base:
            require(re.fullmatch("[0-9a-f]{40}",args.base), "base must be a full Git SHA")
        print(json.dumps(gate(args)))


if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit("BLOCKED: "+str(error))
