"""Loopback-only controller. No project directory is served."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import json, os, re, subprocess, sys, threading, time, wave, webbrowser, shutil
from song_input import validate
from rental import ROOT, checksum

HOST="127.0.0.1"
PORT=8766
RUNS=ROOT/"runs"
TAG=re.compile(r"(?:gpu|a10)-\d{8}-\d{6}-[a-f0-9]{6}")
guard=threading.Lock()
state=dict(busy=False,stage="idle",gpu="",tag="",message="",voices=True)
MODES=["vocal","text2music","cover","guide"]
LABELS=["보컬 강조","텍스트 기반","코드 가이드 적용","가이드 반주"]

def read(p,default=None):
    try:
        return json.loads(p.read_text(encoding="utf8"))
    except (OSError,ValueError):
        return default

def library():
    tracks, files=[],{}
    for run in sorted(RUNS.glob("*-*"),key=lambda p:p.name[4:],reverse=True):
        if not TAG.fullmatch(run.name) or run.is_symlink():
            continue
        base=run/"results/song"
        song=read(base/"song.json")
        plan=read(base/"plan.json")
        manifest=read(run/"verified.json",{})
        if not song or not plan:
            continue
        versions=[]
        for i,mode in enumerate(MODES):
            paths=[base/"guide.wav"] if mode=="guide" else sorted((base/mode).glob("*.wav"))
            for p in paths:
                if p.relative_to(run).as_posix() not in manifest or not p.is_file() or not p.resolve().is_relative_to(run.resolve()):
                    continue
                try:
                    with wave.open(str(p)) as w:
                        seconds=w.getnframes()/w.getframerate()
                except (OSError,wave.Error,EOFError):
                    continue
                key=f"{run.name}-{len(versions)}.wav"
                files[key]=p
                versions.append(dict(key=key,label=LABELS[i],seconds=seconds,mode=mode))
        if versions:
            tracks.append(dict(tag=run.name,title=song["title"],key=plan.get("key","A major"),style=song["style"],bpm=plan["bpm"],
                lyrics=plan["lyrics"],versions=versions,bars=plan["bars"],request=read(run/"request.json"),
                brief=(base/"brief.txt").read_text(encoding="utf8") if (base/"brief.txt").exists() else ""))
    return tracks,files

def collect(tag):
    run=RUNS/tag
    song=read(run/"results/song/song.json")
    title=song["title"]+(" "+song["voice_name"] if song.get("voice_name") else "")
    safe=re.sub(r"[^가-힣a-zA-Z0-9 _-]","",title).strip()[:45] or "곡"
    dest=ROOT/"songs"/(safe+" "+tag)
    dest.mkdir(parents=True,exist_ok=True)
    if not dest.resolve().is_relative_to((ROOT/"songs").resolve()):
        raise ValueError("folder")
    for name,digest in read(run/"verified.json").items():
        src=run/name
        if src.suffix not in (".wav",".mid") or not src.resolve().is_relative_to(run.resolve()):
            continue
        mode=src.parent.name if src.suffix==".wav" and src.name!="guide.wav" else "guide"
        out=dest/(str(MODES.index(mode)+1)+" "+LABELS[MODES.index(mode)]+src.suffix)
        shutil.copyfile(src,out)
        if checksum(out)!=digest:
            raise IOError("checksum")
    (dest/"가사.txt").write_text(read(run/"results/song/plan.json")["lyrics"],encoding="utf-8-sig",newline="")
    return dest

def work(action,payload):
    try:
        args=["--check"] if action=="check" else ["--resume",payload["tag"]] if action=="resume" else ["--studio"]
        with subprocess.Popen([sys.executable,"-u","rental.py",*args],cwd=ROOT,
              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
              env={**os.environ,"PYTHONUTF8":"1"}) as proc:
            if action=="generate":
                proc.stdin.write(json.dumps(payload).encode())
            proc.stdin.close()
            for raw in proc.stdout:
                line=raw.decode("utf8","replace").strip()
                if line.startswith("Run: ") and TAG.fullmatch(line[5:]):
                    state.update(tag=line[5:])
                if line.startswith("Starting ") and line[9:] in MODES+["setup","lyrics"]:
                    state.update(stage=line[9:])
                if line.startswith("GPU 0:"):
                    state.update(gpu=line[7:].split(" (")[0][:35])
                if line.startswith("SHA256 verified:"):
                    state.update(message="로컬 저장 확인 완료")
                if "HOST IDENTIFICATION HAS CHANGED" in line:
                    state.update(message="SSH 호스트 키가 변경됐어요. 대여사에서 지문을 확인해 주세요.")
            if proc.wait():
                raise RuntimeError("job")
        if action!="check":
            state.update(stage="save")
            collect(state["tag"])
        state.update(stage="done",message="GPU 연결 확인 완료" if action=="check" else "곡을 로컬에 저장했어요.")
    except Exception:
        import traceback
        traceback.print_exc()
        if "SSH" not in state["message"]:
            state.update(message="접속 정보와 GPU 상태를 확인해 주세요." if action=="check" else "작업이 중단됐어요. 연결과 작업 로그를 확인해 주세요.")
        state.update(stage="error")
    finally:
        state.update(busy=False)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def reply(self,data,kind="application/json; charset=utf-8",code=200):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; frame-ancestors 'none'")
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except ConnectionError:
            pass
    def local(self):
        return self.headers.get("Host")==f"{HOST}:{PORT}"
    def do_GET(self):
        if not self.local():
            return self.reply({},code=403)
        path=urlsplit(self.path).path
        if path=="/icon.svg":
            return self.reply(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="16" fill="#ff885f"/><circle cx="16" cy="16" r="6" fill="#14151a"/></svg>',"image/svg+xml")
        if path=="/status":
            return self.reply(state.copy())
        if path=="/library":
            return self.reply(library()[0])
        if path in ("/","/main.css","/app.js"):
            name=path[1:] or "index.html"
            return self.reply((ROOT/"web"/name).read_bytes(),{"/":"text/html; charset=utf-8","/main.css":"text/css","/app.js":"text/javascript"}[path])
        if path.startswith("/audio/"):
            file=library()[1].get(path[7:])
            if file:
                return self.reply(file.read_bytes(),"audio/wav")
        return self.reply({},code=404)
    def do_POST(self):
        if not self.local() or self.headers.get("Origin")!=f"http://{HOST}:{PORT}" or self.headers.get("Content-Type")!="application/json":
            return self.reply({},code=403)
        action=self.path[1:]
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=32000 or action not in ("generate","resume","check"):
                raise KeyError()
            data=json.loads(self.rfile.read(size))
            if action=="generate":
                data=validate(data)
            if action=="resume" and (not TAG.fullmatch(data["tag"]) or not (RUNS/data["tag"]/"request.json").exists()):
                raise KeyError()
        except (KeyError,TypeError,ValueError) as exc:
            return self.reply(dict(message=str(exc) if isinstance(exc,ValueError) else "입력을 확인해 주세요."),code=400)
        with guard:
            if state["busy"]:
                return self.reply(dict(message="이미 작업 중이에요."),code=409)
            state.update(busy=True,stage="connect",tag="",message="",action=action)
            if action=="check":
                state.update(gpu="")
            threading.Thread(target=work,args=(action,data)).start()
        self.reply(dict(ok=True))

class LocalServer(ThreadingHTTPServer):
    # Avoid splitting browser requests across two Windows listeners.
    allow_reuse_address = os.name != "nt"

if __name__=="__main__":
    url=f"http://{HOST}:{PORT}"
    try:
        server=LocalServer((HOST,PORT),Handler)
    except OSError:
        from urllib.request import urlopen
        if "--open" in sys.argv and "GPCHAN Records" in urlopen(url,timeout=2).read().decode("utf8"):
            webbrowser.open(url)
            sys.exit(0)
        raise
    print(url,flush=True)
    if "--open" in sys.argv:
        webbrowser.open(url)
    server.serve_forever()
