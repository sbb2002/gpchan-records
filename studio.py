"""Run on the GPU host with Python 3.10+, git, uv and an NVIDIA driver."""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ACE = ROOT/"ACE-Step-1.5"

def run(*args, cwd=ROOT):
    subprocess.run(list(map(str,args)),cwd=cwd,check=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup","demo","song","compare"])
    parser.add_argument("folder",nargs="?",type=Path,default=Path("runs/demo"))
    parser.add_argument("--prompt")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.action=="setup":
        run("nvidia-smi","--query-gpu=name,driver_version,memory.free","--format=csv")
        if not ACE.exists():
            run("git","clone","--depth","1","https://github.com/ACE-Music/ACE-Step-1.5.git",ACE)
        run("git","rev-parse","HEAD",cwd=ACE)
        run("uv","sync","--python","3.11",cwd=ACE)
        run("uv","run","--no-sync","python","-c",
            "import torch; print(torch.__version__,torch.cuda.get_device_name()); x=torch.ones((8,8),device='cuda',dtype=torch.bfloat16 if torch.cuda.get_device_capability()[0]>=8 else torch.float16); print(x.dtype); torch.testing.assert_close(x@x, x*8)",cwd=ACE)
        return
    if args.action=="demo":
        run(sys.executable,"compose.py","demo.json",folder)
        return
    if args.action=="song":
        if not args.prompt or folder.exists():
            parser.error("Provide --prompt and a new output folder")
        run("uv","run","--no-sync","python",ROOT/"write_song.py",args.prompt,folder,cwd=ACE)
    elif not (folder/"guide.wav").exists():
        parser.error("Generate a demo or song first")
    started = time.perf_counter()
    for mode in ("text2music","cover"):
        run("uv","run","--no-sync","python",ROOT/"sing.py",folder,"--mode",mode,cwd=ACE)

    elapsed = time.perf_counter()-started
    print(f"Two audio jobs including model loading: {elapsed:.1f}s")

if __name__=="__main__":
    main()
