"""Read-only compatibility checks for the desktop CLI. No editor session calls."""
import argparse
from hashlib import sha256
import html
import json
import re
import shutil
import subprocess
import sys
from urllib.request import urlopen


GUIDES = {
    "cn/api/guide/cli.html": "f808b72a56910f51a16c608351128b46143d103c75fd333489beb716fe9a9ea5",
    "docs/cli-for-ai.md": "6989a3b51fdca9ca865768f76d9fe4b1e8e3eb7065948fb3a1a4dbcfa45f674e",
}
SOURCE_RESULT = "{ ok: true; value: T } | { ok: false; error: ISCH_SourceError }"
METHODS = {
    "SYS_Environment.getEditorCurrentVersion": ("public",False,"onlySemantic?:boolean","string"),
    "DMT_Project.waitForReady": ("beta",True,"projectUuid?:string,timeoutMs?:number","boolean"),
    "DMT_EditorControl.waitForDocumentReady": ("beta",True,"documentUuidOrTabId:string,timeoutMs?:number","boolean"),
    "SCH_SourcePin.getGeometry": ("beta",True,"options:ISCH_SourcePinGetGeometryOptions",SOURCE_RESULT),
    "SCH_SourceDocument.waitForPersistReady": (
        "beta",True,"options:{ projectId: string } & ISCH_SourceDocumentWaitPersistOptions",SOURCE_RESULT),
    "SCH_Document.waitForAllDocsConsistent": (
        "beta",True,"params?:ISCH_DocumentWaitForAllDocsConsistentParams","ISCH_DocumentWaitForAllDocsConsistentResult"),
}


def web_check(path):
    with urlopen("https://prodocs.lceda.cn/"+path, timeout=15) as response:
        raw = response.read(4_000_001)
    if len(raw) > 4_000_000:
        raise ValueError("document too large")
    text = raw.decode("utf8")
    if path.endswith(".html"):
        main = re.search(r"<main\b[^>]*>(.*?)</main>", text, re.S)
        if not main:
            raise ValueError("guide body missing")
        text = html.unescape(re.sub("<[^>]*>", "", main[1]))
    digest = sha256(" ".join(text.split()).encode()).hexdigest()
    return {"status": "MATCH" if digest == GUIDES[path] else "CHANGED", "sha256": digest}


def query(exe, *args):
    result = subprocess.run([exe,*args], capture_output=True, timeout=15, check=True)
    if args[-1] == "--help":
        return result.stdout.decode("utf8")
    reply = json.loads(result.stdout)
    if not isinstance(reply,dict) or reply.get("ok") is not True or not isinstance(reply.get("value"),dict):
        raise ValueError("invalid CLI response")
    return reply["value"]


def local_check(exe, methods):
    header = query(exe,"--help")
    version = re.search(r"\bPro (\d+)\.(\d+)\.(\d+)",header)
    if not version or tuple(map(int,version.groups())) < (4,1,70):
        raise ValueError("unsupported or unknown desktop CLI")
    for command, option in (("invoke","--session"),("doc api","--method-name"),
                            ("mode query","--session"),("doc format","--class-name")):
        if option not in query(exe,*command.split(),"--help"):
            raise ValueError("help changed: "+command)
    doctor = query(exe,"doctor")
    bridge = "NOT_CONNECTED" if doctor.get("connected") is False else "UNKNOWN"
    if doctor.get("connected") is True:
        bridge = "MATCH" if doctor.get("versionMatch") is True else "REVIEW"
    signatures = {}
    for key in dict.fromkeys((*METHODS,*methods)):
        if not re.fullmatch(r"[A-Za-z_]\w*\.[A-Za-z_]\w*",key):
            raise ValueError("expected Class.method")
        cls, method = key.split(".")
        doc = query(exe,"doc","api","--class-name",cls,"--method-name",method)
        if doc.get("visibility") not in ("public","beta") or not isinstance(doc.get("params"),list):
            raise ValueError("no supported signature: "+key)
        params = ",".join(p["name"]+(":" if p["required"] else "?:")+p["type"] for p in doc["params"])
        actual = (doc["visibility"],doc["isAsync"],params,doc["returns"]["type"])
        if key in METHODS and actual != METHODS[key]:
            raise ValueError("signature changed: "+key)
        signatures[key] = dict(visibility=actual[0],isAsync=actual[1],params=params,
                               returns=actual[3],baseline=key in METHODS)
    return {"status":"PROBED", "version":version[0], "bridge":bridge, "methods":signatures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online",action="store_true",help="compare both official guides")
    parser.add_argument("--docs-only",action="store_true",help="skip local CLI (requires --online)")
    parser.add_argument("--method",action="append",default=[])
    args = parser.parse_args()
    if args.docs_only and (not args.online or args.method):
        parser.error("--docs-only requires --online and no --method")
    report = {"write_authorized":False,"web":"NOT_RUN","local":"NOT_RUN"}
    review = False
    if args.online:
        report["web"] = {}
        for path in GUIDES:
            try:
                item = web_check(path)
            except (OSError, ValueError) as exc:
                item = {"status":"UNAVAILABLE","reason":type(exc).__name__}
            report["web"][path] = item
            review |= item["status"] != "MATCH"
    if not args.docs_only:
        try:
            report["local"] = local_check(shutil.which("lceda-pro") or "lceda-pro",args.method)
            review |= report["local"]["bridge"] != "MATCH"
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            report["local"] = {"status":"REVIEW","reason":str(exc)}
            review = True
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return int(review)


if __name__ == "__main__":
    sys.exit(main())
