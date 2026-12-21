"""Local Windows SSH controller. Never upload credentials or delete the remote run."""
import argparse
import contextlib
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess as sp
import tarfile
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parent
FILES = "voices.json song_input.py studio.py compose.py write_song.py sing.py demo.json test_studio.py README.md ubuntu.sh".split()
PROMPT = "특이점이 오고 있는 지금, 네가 느끼는 감정이나 생각을 노래해줘."

def connection(line):
    m = re.fullmatch(r'ssh\s+-i\s+([\w.-]+\.pem)\s+-p\s+(\d{1,5})\s+([\w.-]+@[\w.-]+)',line.strip())
    if not m or not 0<int(m[2])<65536 or m[3].startswith("-"):
        raise ValueError("Expected ssh -i filename.pem -p PORT user@host")
    return m.groups()

@contextlib.contextmanager
def session():
    name,port,host = connection((ROOT/".portfw").read_text(encoding="utf-8-sig"))
    with tempfile.TemporaryDirectory(dir=ROOT/"runs") as tmp:
        key = Path(tmp)/"identity.pem"
        key.touch()
        if os.name=="nt":
            sid = next(csv.reader([sp.check_output(["whoami","/user","/fo","csv","/nh"],text=True).strip()]))[1]
            sp.run(["icacls",str(key),"/inheritance:r","/grant:r",f"*{sid}:(F)"],check=True,stdout=sp.DEVNULL)
        else:
            key.chmod(0o600)
        shutil.copyfile(ROOT/name,key)
        sp.run(["ssh-keygen","-y","-P","unused","-f",str(key)],check=True,stdout=sp.DEVNULL)
        print("Temporary key permissions verified.",flush=True)
        yield ["ssh","-T","-o","BatchMode=yes","-o","IdentitiesOnly=yes","-o","ConnectTimeout=10",
               "-o","ServerAliveInterval=20","-o","StrictHostKeyChecking=accept-new",
               "-o","UserKnownHostsFile=./.portfw.known_hosts","-i",str(key),"-p",port,host]

def package(path,request=None):
    with tarfile.open(path,"w:gz") as archive:
        if request:
            archive.add(path.parent/"request.json",arcname="request.json",recursive=False)
        for name in FILES:
            src = ROOT/name
            if not src.is_file() or src.is_symlink():
                raise ValueError(name)
            archive.add(src,arcname=name,recursive=False)

def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def receive(ssh, base, local):
    raw = sp.check_output(ssh+[base+"find results -type f -exec sha256sum {} +"])
    manifest = {}
    for line in raw.decode().splitlines():
        digest,name = line.split("  ",1)
        parts = name.split("/")
        if parts[0]!="results" or not re.fullmatch("[a-f0-9]{64}",digest) or not all(
                re.fullmatch(r"[\w][\w .()-]*",p) and not p.endswith((" ",".")) for p in parts):
            raise ValueError("Unexpected manifest entry")
        dst = local/name
        if not dst.resolve().is_relative_to(local.resolve()):
            raise ValueError("Unsafe destination")
        dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists() or checksum(dst)!=digest:
            temp = dst.with_name(dst.name+".partial")
            with temp.open("wb") as f:
                sp.run(ssh+[base+"cat -- "+shlex.quote(name)],stdout=f,check=True)
            if checksum(temp)!=digest:
                raise IOError("SHA256 mismatch: "+name)
            temp.replace(dst)
        manifest[name] = digest
    (local/"verified.json").write_text(json.dumps(manifest,indent=2))
    print("SHA256 verified:",len(manifest),"files in",local,flush=True)
    return manifest

def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--fetch",metavar="RUN_ID")
    parser.add_argument("--resume")
    parser.add_argument("--prompt",default=PROMPT)
    parser.add_argument("--style",choices=["auto","rock","dream","garage"],default="auto")
    parser.add_argument("--render",choices=["vocal","text2music","cover","all"],default="all")
    parser.add_argument("--studio",action="store_true")
    parser.add_argument("--agent",action="store_true")
    args = parser.parse_args()
    request=None
    if args.agent:
        import sys
        from score import compile_request
        request=compile_request(json.load(sys.stdin.buffer),args.render)
    elif args.studio:
        import sys
        from song_input import validate
        request=validate(json.loads(sys.stdin.buffer.read()))
        args.render=request["render"]
    (ROOT/"runs").mkdir(exist_ok=True)
    if not args.fetch and (request or args.check or args.resume):
        from local_gpu import generate,use_local
        if use_local(ROOT,args.resume):
            if args.check:
                sp.run(["nvidia-smi","-L"],check=True)
            else:
                generate(request,args.resume)
            return
    with session() as ssh:
        if args.check:
            sp.run(ssh+["nvidia-smi -L && df -h ."],check=True)
            return
        tag = args.fetch or args.resume or time.strftime("a10-%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:6]
        if not re.fullmatch(r"a10-\d{8}-\d{6}-[a-f0-9]{6}",tag):
            parser.error("Invalid run ID")
        local = ROOT/"runs"/tag
        local.mkdir(exist_ok=bool(args.fetch or args.resume))
        remote = "gpchan-records/"+tag
        base = f"cd {remote} && "
        print("Run:",tag,flush=True)
        if args.fetch:
            receive(ssh,base,local)
            return
        bundle = local/("source-"+uuid.uuid4().hex[:6]+".tar.gz")
        if args.resume and (local/"request.json").is_file():
            request=json.loads((local/"request.json").read_text(encoding="utf8"))
            args.render=request["render"]
        if request:
            (local/"request.json").write_text(json.dumps(request,ensure_ascii=False),encoding="utf8")
        package(bundle,request)
        with bundle.open("rb") as f:
            sp.run(ssh+[(base+"tar xzf -") if args.resume else f"umask 077 && mkdir -p gpchan-records && mkdir {remote} && cd {remote} && mkdir results && tar xzf -"],stdin=f,check=True)
        uv = 'PATH="$PWD/.tools/bin:$PATH" uv run --project ACE-Step-1.5 --no-sync python '
        tasks = [
            ("setup",'sh ubuntu.sh setup && git -C ACE-Step-1.5 rev-parse HEAD > results/commit.txt && PATH="$PWD/.tools/bin:$PATH" uv pip freeze --python ACE-Step-1.5/.venv/bin/python > results/packages.txt'),
            ("lyrics",uv+"write_song.py "+shlex.quote(args.prompt)+" results/song "+args.style),
            ("vocal",uv+"sing.py results/song --vocal --seed 71"),
            ("text2music",uv+"sing.py results/song --mode text2music"),
            ("cover",uv+"sing.py results/song --mode cover")]
        if request:
            tasks[1]=("lyrics",uv+"write_song.py --studio-request results/song")
        if request and request.get("agent_song"):
            tasks[1]=("lyrics",uv+"compose.py --agent results/song")
        if args.render!="all":
            tasks = [(k,v) for k,v in tasks if k in ("setup","lyrics",args.render)]
        if args.resume:
            recovered = receive(ssh,base,local)
            if "results/packages.txt" in recovered:
                tasks = tasks[1:]
            if "results/song/brief.txt" in recovered:
                tasks = [(k,v) for k,v in tasks if k!="lyrics"]
            for mode in ("vocal","text2music","cover"):
                if any(n.startswith("results/song/"+mode+"/") and n.endswith(".params.json") and n[:-12]+".wav" in recovered for n in recovered):
                    tasks = [(k,v) for k,v in tasks if k!=mode]
        for stage,cmd in tasks:
            print("Starting",stage,flush=True)
            try:
                with (local/(stage+".log")).open("ab") as log:
                    with sp.Popen(ssh+[base+cmd],stdout=sp.PIPE,stderr=sp.STDOUT) as p:
                        for line in p.stdout:
                            log.write(line)
                            log.flush()
                            print(line.decode("utf8","replace").rstrip(),flush=True)
                        if p.wait():
                            raise RuntimeError("Failed: "+stage)
            finally:
                manifest = receive(ssh,base,local)
            if stage in ("vocal","text2music","cover") and not any(
                    n.startswith("results/song/"+stage+"/") and n.endswith(".wav") for n in manifest):
                raise RuntimeError("Missing local audio: "+stage)
        print(("All three WAV files" if args.render=="all" else "WAV file")+" verified locally. Rental is still running.")

if __name__=="__main__":
    (ROOT/"runs").mkdir(exist_ok=True)
    with (ROOT/"runs"/"gpu.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("GPU busy: another rental job is running.")
        main()
