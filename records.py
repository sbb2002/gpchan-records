"""Headless song production. UTF-8 JSON on stdout, progress on stderr."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
from compose import arrange, save
from rental import ROOT, checksum
from score import compile_request, load_score, VOICES
from webstudio import collect, RUNS, TAG

RENDERS=("vocal","text2music","cover")

def verify(tag,require_audio=True,export=False):
    if not TAG.fullmatch(tag):
        raise ValueError("Invalid run id")
    local=RUNS/tag
    manifest=json.loads((local/"verified.json").read_text(encoding="utf8"))
    if not manifest:
        raise ValueError("No results")
    for name,digest in manifest.items():
        p=local/name
        if not p.resolve().is_relative_to((local/"results").resolve()) or checksum(p)!=digest:
            raise ValueError("Invalid local file: "+name)
    request=local/"request.json"
    expected=json.loads(request.read_text(encoding="utf8"))["render"] if request.exists() else "all"
    modes=RENDERS if expected=="all" else [expected]
    audio={}
    for mode in modes:
        for name in manifest:
            if name.startswith(f"results/song/{mode}/") and name.endswith(".wav") and name[:-4]+".params.json" in manifest:
                audio[mode]=str(local/name)
    missing=[k for k in modes if k not in audio]
    if require_audio and missing:
        raise ValueError("Missing verified renders: "+", ".join(missing))
    report=dict(run_id=tag,verified=len(manifest),wav=audio,missing=missing,run=str(local))
    if "results/song/plan.json" in manifest and "results/song/song.json" in manifest:
        if request.exists():
            song=json.loads(request.read_text(encoding="utf8")).get("agent_song")
            if song and song["original"]!=json.loads((local/"results/song/plan.json").read_text(encoding="utf8"))["lyrics"]:
                raise ValueError("Submitted lyrics differ from the saved plan")
        if export:
            report["folder"]=str(collect(tag))
    return report

def launch(args,doc=None,raw=None):
    tag=None
    with subprocess.Popen([sys.executable,"-u","rental.py",*args],cwd=ROOT,
        env={**os.environ,"PYTHONUTF8":"1"},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
        if doc is not None:
            proc.stdin.write(json.dumps(doc,allow_nan=False).encode())
        proc.stdin.close()
        tail=[]
        for data in proc.stdout:
            line=data.decode("utf8","replace").strip()
            if line.startswith("Run: ") and TAG.fullmatch(line[5:]):
                tag=line[5:]
                if raw:
                    (RUNS/tag/"draft.yaml").write_bytes(raw)
            if line:
                tail=(tail+[line])[-4:]
            if line.startswith(("Run: ","Starting ","SHA256 verified:","GPU 0:")):
                print(line,file=sys.stderr,flush=True)
        if proc.wait():
            raise RuntimeError(f"Run {tag or 'not started'}: "+ " | ".join(tail)[:800])
    if not tag:
        raise RuntimeError("Missing run id")
    return verify(tag,"--fetch" not in args,export=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("list")
    for cmd in ("generate","preview","validate"):
        p=sub.add_parser(cmd)
        p.add_argument("file",help="YAML or JSON draft, or - for UTF-8 stdin")
        p.add_argument("--voice",choices=("original","auto",*VOICES))
        if cmd=="generate":
            p.add_argument("--render",choices=(*RENDERS,"all"),default="vocal")
    for cmd in ("resume","fetch","verify"):
        sub.add_parser(cmd).add_argument("run_id")
    args=parser.parse_args()
    if args.command=="list":
        return dict(drafts=[str(f.relative_to(ROOT)) for f in sorted((ROOT/"drafts").rglob("*")) if f.suffix in (".yaml",".yml",".json")],
                    runs=sorted((f.name for f in RUNS.glob("*-*") if TAG.fullmatch(f.name)),key=lambda tag:tag[4:],reverse=True))
    if args.command=="verify":
        return verify(args.run_id)
    if args.command in ("resume","fetch"):
        if not TAG.fullmatch(args.run_id):
            raise ValueError("Invalid run id")
        if args.command=="fetch" and args.run_id.startswith("gpu-"):
            return verify(args.run_id,require_audio=False,export=True)
        return launch(["--"+args.command,args.run_id])
    raw=sys.stdin.buffer.read(65537) if args.file=="-" else Path(args.file).read_bytes()
    doc=load_score(raw)
    if args.voice:
        doc.setdefault("direction",{})["voice"]=args.voice
        raw=json.dumps(doc,ensure_ascii=False,indent=2).encode("utf8")
    render=getattr(args,"render","vocal")
    song=compile_request(doc,render)["agent_song"]
    plan=arrange(song)
    if args.command=="generate":
        return launch(["--agent","--render",render],doc,raw)
    result=dict(title=song["title"],voice=song.get("voice","original"),author=song["author"],bpm=plan["bpm"],key=plan["key"],guide_seconds=round(plan["duration"],2),bars=len(plan["bars"]))
    if args.command=="preview":
        out=RUNS/("preview-"+uuid.uuid4().hex[:10])
        save(song,out)
        result["guide"]=str(out/"guide.wav")
    return result

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf8")
    sys.stderr.reconfigure(encoding="utf8")
    try:
        print(json.dumps(dict(ok=True,**main()),ensure_ascii=False))
    except Exception as exc:
        print(json.dumps(dict(ok=False,error=str(exc)),ensure_ascii=False))
        sys.exit(1)
