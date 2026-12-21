"""Compare PCM WAVs at fixed guide bar boundaries. Requires numpy."""
import json
import sys
import wave
from pathlib import Path
import numpy as np
from compose import CHORDS

def inspect(path, plan):
    with wave.open(str(path)) as f:
        sr = f.getframerate()
        assert f.getsampwidth()==2, "Expected 16-bit PCM"
        x = np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,f.getnchannels()) / 32768.
    mono = x.mean(axis=1)
    hop = 240*sr/plan["bpm"]
    size = round(.32*sr)
    win = np.hanning(size)
    freq = np.fft.rfftfreq(size,1/sr)
    band = (freq>=65)&(freq<1000)
    classes = np.rint(69+12*np.log2(freq[band]/440)).astype(int)%12
    bars = []
    for i,bar in enumerate(plan["bars"]):
        chunk = mono[round(i*hop):round((i+1)*hop)]
        if len(chunk)<size:
            break
        chroma = np.zeros(12)
        for j in range(0,len(chunk)-size+1,size//2):
            spectrum = abs(np.fft.rfft(win*chunk[j:j+size]))[band]
            chroma += np.bincount(classes,weights=spectrum,minlength=12)
        tones = sorted({n%12 for n in CHORDS[bar["chord"]]})
        bars.append(round(float(chroma[tones].sum()/max(chroma.sum(),1e-9)),4))
    return dict(seconds=round(len(x)/sr,3),sample_rate=sr,channels=x.shape[1],
                peak=round(float(abs(x).max()),5),rms_dbfs=round(float(10*np.log10(max(np.mean(x*x),1e-12))),2),
                mean_chord_band_share=round(float(np.mean(bars)),4) if bars else None,by_bar=bars)

if __name__=="__main__":
    folder = Path(sys.argv[1])
    plan = json.loads((folder/"plan.json").read_text(encoding="utf8"))
    report = {p.relative_to(folder).as_posix():inspect(p,plan) for p in folder.rglob("*.wav")}
    (folder.parent/(folder.name+"-audio.json")).write_text(json.dumps(report,indent=2),encoding="utf8")
    for k,v in report.items():
        print(k,{key:value for key,value in v.items() if key!="by_bar"})
