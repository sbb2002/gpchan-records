"""Local CUDA worker for webstudio and records. No SSH or remote packaging."""
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import time
import uuid
from studio import ROOT, ACE

RENDERS = {
    "vocal": ("--vocal", "--seed", "71"),
    "text2music": ("--mode", "text2music"),
    "cover": ("--mode", "cover"),
}

def use_local(root, resume=None):
    if resume:
        return resume.startswith("gpu-")
    backend = os.environ.get("GPCHAN_BACKEND", "auto")
    if backend not in ("auto", "local", "rental"):
        raise ValueError("GPCHAN_BACKEND must be auto, local or rental")
    return backend == "local" or (backend == "auto" and not (root / ".portfw").exists())

def stage(run, name, command):
    print("Starting", name, flush=True)
    with (run / (name+".log")).open("ab") as log:
        with sp.Popen(command, cwd=run, stdout=log, stderr=sp.STDOUT,
                      env={**os.environ, "PYTHONUTF8":"1"}) as proc:
            if proc.wait():
                raise RuntimeError(f"See {run / (name+'.log')}")

def store_manifest(run):
    from rental import checksum
    data = {p.relative_to(run).as_posix():checksum(p)
            for p in (run/"results").rglob("*") if p.is_file() and not p.is_symlink()}
    tmp = run/"verified.tmp"
    tmp.write_text(json.dumps(data,indent=2), encoding="utf8")
    tmp.replace(run/"verified.json")
    print("SHA256 verified:",len(data),"files in",run,flush=True)

def generate(request, resume=None):
    tag = resume or time.strftime("gpu-%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:6]
    if not re.fullmatch(r"gpu-\d{8}-\d{6}-[a-f0-9]{6}",tag):
        raise ValueError("Invalid local run ID")
    run = ROOT/"runs"/tag
    if resume:
        request = json.loads((run/"request.json").read_text(encoding="utf8"))
    else:
        run.mkdir(parents=True)
        (run/"request.json").write_text(json.dumps(request,ensure_ascii=False),encoding="utf8")
    print("Run:",tag,flush=True)
    folder = run/"results/song"
    folder.parent.mkdir(exist_ok=True)
    worker = ACE/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    if not worker.is_file():
        stage(run,"setup",[sys.executable,ROOT/"studio.py","setup"])
    if not (folder/"brief.txt").is_file():
        if request.get("agent_song"):
            cmd = [sys.executable,ROOT/"compose.py","--agent",folder]
        else:
            cmd = [worker,ROOT/"write_song.py","--studio-request",folder]
        stage(run,"lyrics",cmd)
    store_manifest(run)
    for name,flags in RENDERS.items():
        if request["render"] not in ("all",name):
            continue
        def complete():
            return any(p.with_suffix(".params.json").is_file() for p in (folder/name).glob("*.wav"))
        if not complete():
            stage(run,name,[worker,ROOT/"sing.py",folder,*flags])
            if not complete():
                raise RuntimeError("Missing local output: "+name)
            store_manifest(run)
