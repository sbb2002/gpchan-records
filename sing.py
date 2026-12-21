"""Run with the ACE-Step project's Python environment."""
import argparse
import time
import json
import os
from pathlib import Path

def precision(capability):
    return "bfloat16" if capability[0] >= 8 else "float16"

def options(folder, mode, strength):
    plan = json.loads((folder/"plan.json").read_text(encoding="utf8"))
    args = dict(task_type=mode, caption=plan["caption"],lyrics=plan["lyrics"],
                vocal_language="ko",bpm=plan["bpm"],timesignature="4",
                keyscale=plan.get("key","A major"), duration=plan["duration"],inference_steps=8,
                thinking=False,use_cot_metas=False,use_cot_caption=False,use_cot_lyrics=False)
    if mode=="cover":
        args.update(src_audio=str((folder/"guide.wav").resolve(strict=True)),audio_cover_strength=strength)
    return args

if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--mode",choices=["cover","text2music"],default="text2music")
    parser.add_argument("--strength",type=float,default=.55)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--vocal",action="store_true",help="Clean lead with 5Hz audio planning")
    a = parser.parse_args()
    if not 0<=a.strength<=1:
        parser.error("strength must be 0..1")
    args = options(a.folder,a.mode,a.strength)
    import torch
    os.environ.setdefault("ACESTEP_DTYPE",precision(torch.cuda.get_device_capability()))
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.inference import GenerationParams,GenerationConfig,generate_music
    import acestep
    import soundfile as sf
    import numpy as np
    print(torch.cuda.get_device_name(),torch.cuda.get_device_capability(),os.environ["ACESTEP_DTYPE"])
    small_gpu = torch.cuda.get_device_properties(0).total_memory <= 13 * 1024**3
    handler = AceStepHandler()
    status,ok = handler.initialize_service(project_root=str(Path(acestep.__file__).resolve().parents[1]),
        config_path="acestep-v15-turbo",device="cuda",use_flash_attention=False,offload_to_cpu=True,offload_dit_to_cpu=small_gpu)
    if not ok:
        raise RuntimeError(status)
    config = GenerationConfig(batch_size=1,use_random_seed=False,seeds=[a.seed],audio_format="wav")
    lm = LLMHandler()
    if a.vocal:
        if a.mode!="text2music":
            parser.error("--vocal requires text2music")
        profile=json.loads((a.folder/"plan.json").read_text(encoding="utf8")).get("voice","original")
        if profile=="original":
            args["caption"]="Clear Korean lead singing from the first beat, crisp diction, prominent dry lead vocal, "+args["caption"]
        else:
            args["caption"]+=", lead enters on the first beat, vocals upfront"
        args.update(thinking=True,duration=max(46,round(args["duration"]*1.2)))
        status,ok = lm.initialize(str(Path(acestep.__file__).resolve().parents[1]/"checkpoints"),"acestep-5Hz-lm-1.7B",backend="pt",device="cuda",offload_to_cpu=small_gpu)
        if not ok:
            raise RuntimeError(status)
    out = a.folder.resolve()/("vocal" if a.vocal else a.mode)
    out.mkdir(exist_ok=True)
    torch.cuda.synchronize()
    started = time.perf_counter()
    result = generate_music(handler,lm,GenerationParams(**args),config,save_dir=str(out))
    torch.cuda.synchronize()
    seconds = time.perf_counter()-started
    if not result.success or not result.audios:
        raise RuntimeError(result.error)
    path = Path(result.audios[0]["path"])
    data,sr = sf.read(path)
    if not np.isfinite(data).all() or len(data)<sr or np.max(np.abs(data))<.001:
        raise RuntimeError("Invalid or silent audio")
    path.with_suffix(".params.json").write_text(json.dumps(dict(args,seed=a.seed,gpu=torch.cuda.get_device_name(),requested_dtype=os.environ["ACESTEP_DTYPE"],generation_seconds=seconds,peak_allocated_mib=torch.cuda.max_memory_allocated()/2**20),ensure_ascii=False,indent=2),encoding="utf8")
    print(path,len(data)/sr,"seconds")
