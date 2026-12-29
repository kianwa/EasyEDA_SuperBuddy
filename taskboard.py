"""Read the public backlog as machine-readable work orders."""
import argparse
import json
from pathlib import Path
import re


def cards():
    root = Path(__file__).resolve().parent
    names = dict(re.findall(r"^\| ([AT]\d\d) \| ([^|]+?) \|", (root/"README.md").read_text("utf8"), re.M))
    result = {}
    for line in (root/"docs/tasks.md").read_text("utf8").splitlines():
        if line.startswith("## "):
            group, title = line[3:].split(" ",1)
            if names.get(group) != title:
                raise ValueError(line)
        if not re.match(r"^\| [A-Z]\d",line):
            continue
        key, env, task, metric = map(str.strip,line.strip("|").split("|"))
        if key in result or not re.search(r"\d",metric) or ("-" in key and not key.startswith(group+"-")):
            raise ValueError(line)
        result[key] = dict(id=key, capability=group, title=title, environment=env,
                           objective=task, acceptance=metric)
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
    args = cli.parse_args()
    items = cards()
    if args.id and args.id not in items:
        cli.error("unknown task")
    matches = [x for k,x in items.items() if k not in args.exclude and
               (not args.id or k==args.id) and (not args.env or x["environment"]==args.env)
               and (not args.capability or x["capability"]==args.capability)]
    print(json.dumps(dict(protocol="superbuddy/task/1", tasks=matches[:1] if args.next else matches,
        action="CHECK_DUPLICATES" if matches else "TRIAGE",
        instructions="docs/contribution-flow.md", publish=False),ensure_ascii=False,indent=2))
