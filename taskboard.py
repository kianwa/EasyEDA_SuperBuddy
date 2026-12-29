"""Read the public backlog as machine-readable work orders."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
TASKS = ROOT/"docs/tasks.md"
HALL = ROOT/"docs/contribution-tasks.md"
REPO = "kianwa/EasyEDA_SuperBuddy"
WEB = "https://github.com/"+REPO
STAGES = {None:"待核实", 0:"待认领", 25:"已认领", 50:"开发中", 75:"待验收",
          90:"已合并", 100:"已验收"}


def progress(issues, pulls):
    states = {}
    for kind, rows in (("issues", issues), ("pull", pulls)):
        for row in rows:
            match = re.match(r"^\[([A-Z]\d\d(?:-\d\d)?)\]", row["title"])
            if not match:
                continue
            if kind == "issues":
                if "pull_request" in row or row["state"] != "open":
                    continue
                percent = 25 if row["assignees"] else 0
            elif row["base"]["ref"] != "main":
                continue
            elif row["merged_at"]:
                percent = 100 if any(x["name"]=="task:verified" for x in row["labels"]) else 90
            elif row["state"] == "open":
                percent = 50 if row["draft"] else 75
            else:
                continue
            key = match[1]
            states[key] = max(states.get(key, (-1,)), (percent, int(row["number"]), kind))
    return states


def leaders(rows):
    users = [(r["login"], int(r["contributions"])) for r in rows if r["type"]=="User"
             and re.fullmatch(r"[a-zA-Z0-9-]+", r["login"])]
    return sorted(users, key=lambda x:(-x[1],x[0].lower()))[:10]


def github(endpoint):
    raw = subprocess.check_output(["gh", "api", "--paginate", "--slurp",
        f"repos/{REPO}/{endpoint}"], timeout=120)
    return [row for page in json.loads(raw) for row in page]


def refresh():
    if not (ROOT/".git").exists():
        raise ValueError("refresh only in a source checkout")
    states = progress(github("issues?state=open&per_page=100"),
                      github("pulls?state=all&base=main&per_page=100"))
    top = leaders(github("contributors?per_page=100"))
    lines = []
    for line in TASKS.read_text("utf8").splitlines():
        if line.startswith("| ID |"):
            line = "| ID | 环境 | 动作与输入 | 最低验收 | 完成度 |"
        elif line.startswith("|---"):
            line = "|---|---|---|---|---|"
        elif re.match(r"^\| [A-Z]\d",line):
            fields = line.split("|")
            key = fields[1].strip()
            label = STAGES[None]
            if key in states:
                pct, number, kind = states[key]
                label = f"[{pct}% {STAGES[pct]}]({WEB}/{kind}/{number})"
            line = "|".join(fields[:5])+f"| {label} |"
        lines.append(line)
    text = "\n".join(lines)+"\n"
    counts = Counter(x["status"] for x in cards(text).values())
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    board = ["<!-- board:start -->", "", "## 任务进度", "",
             f"**[已验收 {counts['已验收']} / 200](tasks.md)** · GitHub 快照：{stamp}", "",
             "| "+" | ".join(STAGES.values())+" |", "|---"*len(STAGES)+"|",
             "| "+" | ".join(str(counts[s]) for s in STAGES.values())+" |",
             "", "## 前 10 名贡献者", ""]
    if top:
        board += ["| 排名 | GitHub 账号 | 提交数 |", "|---|---|---|"]
        board += [f"| {i} | [@{name}](https://github.com/{name}) | {n} |"
                  for i,(name,n) in enumerate(top,1)]
    else:
        board.append("暂无 GitHub 可归属的公开个人账号。匿名提交不归到仓库所有者名下。")
    board += ["", f"[查看 GitHub 贡献记录]({WEB}/graphs/contributors)", "", "<!-- board:end -->"]
    hall = HALL.read_text("utf8")
    if hall.count("<!-- board:start -->")!=1 or hall.count("<!-- board:end -->")!=1:
        raise ValueError("missing board markers")
    updated = re.sub(r"<!-- board:start -->.*?<!-- board:end -->", "\n".join(board), hall, flags=re.S)
    TASKS.write_text(text,encoding="utf8",newline="\n")
    HALL.write_text(updated,encoding="utf8",newline="\n")


def cards(text=None):
    root = Path(__file__).resolve().parent
    names = dict(re.findall(r"^\| ([AT]\d\d) \| ([^|]+?) \|", (root/"README.md").read_text("utf8"), re.M))
    result = {}
    for line in (TASKS.read_text("utf8") if text is None else text).splitlines():
        if line.startswith("## "):
            group, title = line[3:].split(" ",1)
            if names.get(group) != title:
                raise ValueError(line)
        if not re.match(r"^\| [A-Z]\d",line):
            continue
        key, env, task, metric, stage = map(str.strip,line.strip("|").split("|"))
        pct, url = None, None
        if stage != STAGES[None]:
            m = re.fullmatch(r"\[(\d+)% (\S+)\]\(("+re.escape(WEB)+r"/(?:issues|pull)/\d+)\)",stage)
            if not m or STAGES.get(int(m[1]))!=m[2]:
                raise ValueError(stage)
            pct, url = int(m[1]), m[3]
        if key in result or not re.search(r"\d",metric) or ("-" in key and not key.startswith(group+"-")):
            raise ValueError(line)
        result[key] = dict(id=key, capability=group, title=title, environment=env,
                           objective=task, acceptance=metric, progress=pct, status=STAGES[pct], evidence=url)
    if len(result)!=200 or len(names)!=23 or set(names)!={x["capability"] for x in result.values()}:
        raise ValueError("incomplete task map")
    return result


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--id")
    cli.add_argument("--capability")
    cli.add_argument("--env")
    cli.add_argument("--exclude",nargs="*",default=[])
    cli.add_argument("--next",action="store_true")
    cli.add_argument("--summary",action="store_true")
    cli.add_argument("--refresh",action="store_true",help="refresh local Markdown via read-only GitHub API")
    args = cli.parse_args()
    if args.refresh:
        refresh()
    items = cards()
    if args.summary or args.refresh:
        ranks = re.findall(r"^\| \d+ \| \[@([\w-]+)\]\(https://github.com/[\w-]+\) \| (\d+) \|",
                           HALL.read_text("utf8"),re.M)
        print(json.dumps(dict(total=len(items),counts=Counter(x["status"] for x in items.values()),
            top10=[dict(login=name,commits=int(n)) for name,n in ranks]),ensure_ascii=False))
        sys.exit()
    if args.id and args.id not in items:
        cli.error("unknown task")
    matches = [x for k,x in items.items() if k not in args.exclude and
               (not args.next or x["progress"] in (None,0)) and
               (not args.id or k==args.id) and (not args.env or x["environment"]==args.env)
               and (not args.capability or x["capability"]==args.capability)]
    if args.next:
        matches.sort(key=lambda x:x["progress"] is None)
    print(json.dumps(dict(protocol="superbuddy/task/1", tasks=matches[:1] if args.next else matches,
        action="CHECK_DUPLICATES" if matches else "TRIAGE",
        instructions="docs/contribution-flow.md", publish=False),ensure_ascii=False,indent=2))
