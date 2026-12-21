"""Approximate sung Korean transcription, no lyric prompt."""
import subprocess
from pathlib import Path
import numpy as np
from transformers import WhisperProcessor, WhisperForConditionalGeneration
repo = "openai/whisper-small"
p = WhisperProcessor.from_pretrained(repo)
m = WhisperForConditionalGeneration.from_pretrained(repo).cuda()
for path in sorted(Path("results/song").glob("*/*.wav")):
    x = np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar","16000","-f","f32le","-"]),np.float32)
    print(path,flush=True)
    for t in range(0,len(x)-32000,320000):
        a = p(x[t:t+320000],sampling_rate=16000,return_tensors="pt",return_attention_mask=True)
        b = m.generate(a.input_features.cuda(),attention_mask=a.attention_mask.cuda(),language="ko",task="transcribe",num_beams=4,no_repeat_ngram_size=4,max_new_tokens=112)
        print(t//16000,p.batch_decode(b,skip_special_tokens=True)[0],flush=True)
