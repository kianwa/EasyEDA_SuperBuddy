"""Bounded ChatML tool calls; no model receives a project file or can issue commands."""
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile

from .common import digest, parse, require
from .intent import brief, guard
from .power import compare
from .runtime import doctor, isolated


GRAMMAR = r'''root ::= "{\"voltage_V\":" n ",\"continuous_A\":" n ",\"peak_A\":" n ",\"drop_mV\":" n ",\"tool\":\"" ("compare" | "scope") "\"}"
n ::= "null" | [0-9]+ ("." [0-9]+)?
'''
SYSTEM = ("Extract only the supply voltage, rated current, peak current and loop drop in the input. "
          "Use null for missing values. Use compare only for a passive fan interposer. "
          "Use scope for all other boards, including active drivers and controllers.")
RETRY = ("Extract voltage, rated and peak currents and loop drop in order. "
         "Copy every explicit value. Use compare for the fan bridge.")
TRAIN = ('Example: fan interposer 12 V supply, rated 3 A, peak 6 A, loop drop 100 mV.\n'
         '{"voltage_V":12,"continuous_A":3,"peak_A":6,"drop_mV":100,"tool":"compare"}\n'
         'Example: fan bridge 5 V supply, rated 1 A, peak unknown, loop drop 80 mV.\n'
         '{"voltage_V":5,"continuous_A":1,"peak_A":null,"drop_mV":80,"tool":"compare"}\nInput: ')
INVESTIGATE = ("Choose a tool for the indicated failing constraint. Use via for a via, "
               "terminal for terminal, drop for drop.")
CHOICE = r'root ::= "{\"inspect\":\"" ("terminal" | "via" | "drop" | "loss") "\"}"'


def prompt_bytes(system,user):
    require("<|" not in user and len(user)<=800,"untrusted or oversized chat delimiters; use host mode")
    return f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n".encode()


def focus(screen):
    row = screen["candidates"][0] if screen["selected"] else screen["candidates"][-1]
    return next((k for k in ("terminal_A","peak_terminal_A","drop_mV","via_A","loss_W")
                 if k in row["findings"]),None)


def investigate(screen, tool):
    # One model-selected view of a completed numerical result, never a gate or write permission.
    column = {"terminal":"terminal_A","via":"via_A","drop":"drop_mV","loss":"loss_W"}[tool]
    if tool=="terminal" and focus(screen)=="peak_terminal_A":
        column = "peak_terminal_A"
    return dict(field=column,slack={r["option"]:round(r["margins"][column],6) for r in screen["candidates"]})


def sha_file(f):
    h = hashlib.sha256()
    with f.open("rb") as stream:
        while chunk:=stream.read(1024*1024):
            h.update(chunk)
    return h.hexdigest()


class LocalModel:
    def __init__(self, runner, model, extra=""):
        require(runner and model and runner.is_absolute() and model.is_absolute() and
                runner.is_file() and model.is_file() and model.suffix.lower()==".gguf", "local runner / GGUF required")
        self.runner,self.model = runner.resolve(),model.resolve()
        self.extra = extra
        self.budget = doctor()["budget"]
        require(self.budget["inference"]=="local-optional" and
                model.stat().st_size/2**20+512 < self.budget["available_mib"],"use host model: limited RAM")
        self.identity = dict(model=model.name,gguf_sha256=sha_file(model),runner_sha256=sha_file(runner),
                             context=self.budget["context"],threads=self.budget["threads"])

    def ask(self, system, user, grammar):
        prompt = prompt_bytes(system,user)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder/"question.txt"
            source.write_bytes(prompt)
            cmd = [self.runner,"-m",self.model,"-f",source,"--no-conversation","--no-escape","--simple-io",
                   "--grammar",grammar,"-t",str(self.budget["threads"]),"-c",str(self.budget["context"]),
                   "-n","96","--temp","0","--seed","9","--no-display-prompt","--no-warmup","--color","off"]
            r = subprocess.run(cmd,cwd=folder,env=isolated(folder),capture_output=True,timeout=90)
        require(not r.returncode and 0<len(r.stdout)<4096,"local model failed or empty")
        raw = r.stdout.decode("utf8").strip().removesuffix("[end of text]").strip()
        data = parse(raw)
        stats = re.search(rb"prompt eval time\s*=.*?/\s*(\d+) tokens",r.stderr)
        return data,dict(prompt_sha256=digest(prompt),raw=raw,
                         prompt_tokens=int(stats[1]) if stats else None)

    def propose(self,text,profile):
        brief(text)
        proposal,record = self.ask(SYSTEM,self.extra+TRAIN+text,GRAMMAR)
        trace = dict(**self.identity,calls=[record])
        issues = guard(text,proposal)
        if issues and all(i.startswith("MODEL_MISMATCH_") for i in issues):
            # One independent reread of the raw request. Never substitute the guard's answer.
            proposal,retry = self.ask(RETRY,text,GRAMMAR)
            trace["calls"].append(retry)
            trace["retried"] = issues
            issues = guard(text,proposal)
        if issues:
            return proposal,trace
        screen = compare(proposal,profile)
        problem = focus(screen)
        if problem:
            action,second = self.ask(INVESTIGATE,"Investigate: "+problem,CHOICE)
            trace["calls"].append(second)
            trace["investigation"] = investigate(screen,action["inspect"])
            trace["target"] = problem
        return proposal,trace
