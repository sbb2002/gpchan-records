"""Offline 4/4 arranger. One line per two bars. No model or package imports."""
import json
import math
import random
import struct
import sys
import wave
from array import array
from pathlib import Path

STYLES = {
    "garage": (132, "UK garage pop, swung two-step, rubber sub bass, chopped Rhodes, dry rim clicks"),
    "rock": (156, "Modern alt rock, live syncopated bass, palm muted guitars opening into wide octave riffs, tight snare"),
    "dream": (104, "Dream pop, granular pads, warm electric piano, offbeat muted guitar, restrained electronic drums"),
}
# Each chord has an independent bass and close-position upper notes, MIDI pitches.
CHORDS = {
    "F#m7": (42,57,61,64,66), "Dmaj7": (38,57,61,62,66),
    "Aadd9": (45,59,61,64,69), "E": (40,56,59,64,68),
    "C#7": (37,56,59,61,65), "C#m7": (37,56,59,61,64),
    "Bm7": (35,57,59,62,66), "Dm6": (38,57,59,62,65),
}
LOOPS = {
    "intimate": "F#m7 Dmaj7 Aadd9 E",
    "tense": "Bm7 C#m7 Dmaj7 C#7",
    "lift": "Dmaj7 E C#m7 F#m7",
    "wistful": "Bm7 Dm6 Aadd9 E",
    "resolve": "Dmaj7 E Aadd9 Aadd9",
}
PARTS = ("Verse","Pre-Chorus","Chorus","Bridge","Outro")

def arrange(song):
    for k in ("title","intent","sound"):
        if not isinstance(song[k], str) or not song[k].strip():
            raise ValueError(k)
    bpm, style = STYLES[song["style"]]
    if song.get("source")=="agent":
        bpm = song["bpm"]
    bars, lyrics = [], []
    manual = song.get("mode")=="manual" and isinstance(song.get("original"),str)
    low,high = (1,64) if manual else (2,8)
    if not isinstance(song["sections"], list) or not low <= len(song["sections"]) <= high:
        raise ValueError("sections")
    for section in song["sections"]:
        part, mood, lines = (section[k] for k in ("part","mood","lines"))
        if part not in PARTS or not isinstance(lines,list) or len(lines) not in ((1,2,3,4) if manual else (2,4)):
            raise ValueError("part or lines")
        if not manual and any(not isinstance(x,str) or not 1 <= len(x.strip()) <= 32 or
               any(c in x for c in "[]\r\n") for x in lines):
            raise ValueError("lyric line")
        lyrics.extend(["["+part+"]", *lines, ""])
        progression = LOOPS[mood].split()
        if song.get("source")=="agent" and section.get("chords"):
            progression = section["chords"]
        for j in range(len(lines)*2):
            chord = progression[j % len(progression)]
            bars.append(dict(part=part, mood=mood, chord=chord, time=round(len(bars)*240/bpm,3)))
    if not manual and "[Chorus]" not in lyrics:
        raise ValueError("missing Chorus")
    tone=song.get("voice_tone","")
    return dict(voice=song.get("voice","original") if tone else "original", bpm=bpm, key=song.get("key","A major") if song.get("source")=="agent" else "A major", duration=len(bars)*240/bpm, bars=bars,
                caption=(tone+". " if tone else "")+style+", "+song["sound"], lyrics=song["original"] if manual else "\n".join(lyrics))

def notes(plan):
    for i, bar in enumerate(plan["bars"]):
        bass,*keys = CHORDS[bar["chord"]]
        start = i*4
        lift = bar["part"] == "Chorus"
        for key in keys:
            yield start, 3.75, 0, key, 68 if lift else 50
        for beat in ([0,1.5,2.5,3.5] if lift else [0,2.5]):
            yield start+beat, .45 if lift else 1.45, 1, bass, 84
        for beat in ([0,2.5] if plan["bpm"]==132 else [0,2]):
            yield start+beat,.25,9,36,96
        if i or lift:
            for beat in [1,3]:
                yield start+beat,.22,9,38,72
            for j in range(8 if lift else 4):
                yield start+j*(.5 if lift else 1)+(.07 if j%2 else 0),.08,9,42,35

def vlq(n):
    out = [n & 127]
    while n > 127:
        n >>= 7
        out.insert(0,128 | (n & 127))
    return bytes(out)

def midi(plan, events):
    track = bytearray(b"\x00\xff\x51\x03"+round(60000000/plan["bpm"]).to_bytes(3,"big"))
    track.extend(b"\x00\xc0\x04\x00\xc1\x21")
    data = []
    for t,d,c,n,v in events:
        for tick, vel in [(round(t*480),v),(round((t+d)*480),0)]:
            data.append((tick,bytes([144+c,n,vel])))
    prev = 0
    for tick,msg in sorted(data):
        track.extend(vlq(tick-prev)+msg)
        prev = tick
    track.extend(vlq(len(plan["bars"])*1920-prev)+b"\xff\x2f\x00")
    return struct.pack(">4sIHHH4sI",b"MThd",6,0,1,480,b"MTrk",len(track))+track

def render(plan, events, path):
    rate = 24000
    scale = rate*60/plan["bpm"]
    buf = array("i",[0])*round(rate*plan["duration"])
    rng = random.Random(42)
    cache = {}
    for t,d,c,n,v in events:
        pos = round(t*scale)
        if (d,c,n,v) not in cache:
            size = round(d*scale)
            samples = array("i")
            w = math.tau*440*2**((n-69)/12)
            for j in range(size):
                s = j/rate
                if c==9:
                    x = math.sin(310*s+13*(1-math.exp(-55*s))) if n==36 else rng.uniform(-1,1)
                    x *= math.exp(-s*(17 if n==36 else 32 if n==38 else 90))
                else:
                    x = (math.sin(w*s)+.21*math.sin(2*w*s))*min(1,s*120)*math.exp(-s)
                samples.append(round(x*v*(90 if c else 31)*min(1,(size-j)/600)))
            cache[d,c,n,v] = samples
        for j,x in enumerate(cache[d,c,n,v]):
            buf[pos+j] += x
    gain = 27000/max(1,max(map(abs,buf)))
    pcm = array("h",(round(a*gain) for a in buf))
    if sys.byteorder=="big":
        pcm.byteswap()
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,rate,0,"NONE",""))
        f.writeframes(pcm.tobytes())

def save(song, folder):
    plan = arrange(song)
    folder.mkdir(parents=True,exist_ok=False)
    for name,data in [("song",song),("plan",plan)]:
        (folder/(name+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    events = list(notes(plan))
    (folder/"guide.mid").write_bytes(midi(plan,events))
    render(plan,events,folder/"guide.wav")

if __name__=="__main__":
    folder=Path(sys.argv[2])
    if sys.argv[1]=="--agent":
        request=json.loads(Path("request.json").read_text(encoding="utf8"))
        song=request["agent_song"]
        import tempfile
        with tempfile.TemporaryDirectory(dir=folder.parent) as stage:
            tmp=Path(stage)/"song"
            save(song,tmp)
            (tmp/"brief.txt").write_text(song["author"]+" · "+song["intent"],encoding="utf8")
            tmp.rename(folder)
    else:
        save(json.loads(Path(sys.argv[1]).read_text(encoding="utf8")),folder)
