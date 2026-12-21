"""Compile an agent's local score to the existing studio request format."""
import json
from pathlib import Path

VOICES=json.loads(Path(__file__).with_name("voices.json").read_text(encoding="utf8"))

def resolve_voice(author,choice):
    if choice=="auto":
        return next((k for k,v in VOICES.items() if author in (v["name"],k)), "original")
    if choice!="original" and choice not in VOICES:
        raise ValueError("Unknown voice")
    return choice

from compose import CHORDS, LOOPS, STYLES, PARTS, arrange
from song_input import sections, validate

def load_score(raw):
    if len(raw)>65536:
        raise ValueError("draft exceeds 64 KiB")
    text=raw.decode("utf-8-sig")
    if text.lstrip().startswith("{"):
        return json.loads(text)
    try:
        import yaml
    except ImportError:
        raise ValueError("Install PyYAML with python -m pip install PyYAML, or use JSON")
    class Loader(yaml.SafeLoader):
        def compose_node(self,parent,index):
            if self.check_event(yaml.AliasEvent):
                raise ValueError("YAML aliases are not supported")
            return super().compose_node(parent,index)
        def construct_mapping(self,node,deep=False):
            result=super().construct_mapping(node,deep)
            if len(result)!=len(node.value):
                raise ValueError("Duplicate YAML key")
            return result
    try:
        return yaml.load(text,Loader=Loader)
    except yaml.YAMLError as exc:
        raise ValueError(str(exc)) from exc

def string(value):
    if not isinstance(value,str) or not value.strip() or "\0" in value:
        raise ValueError("Expected nonempty string")
    return value

def compile_request(doc,render="vocal"):
    if not isinstance(doc,dict) or doc.get("version",1)!=1 or doc.get("language","ko")!="ko":
        raise ValueError("Expected song v1, language ko")
    title=string(doc["title"])
    direction=doc.get("direction",{})
    if not isinstance(direction,dict):
        raise ValueError("direction must be an object")
    genre=string(direction.get("genre",doc.get("style","auto")))
    style=doc.get("style","auto")
    if style=="auto":
        style=next((k for k in STYLES if k in genre.lower()),"dream" if "팝" in genre else "rock")
    if style not in STYLES:
        raise ValueError("style must be rock, dream, garage or auto")
    bpm=direction.get("bpm",STYLES[style][0])
    key=direction.get("key","A major")
    if type(bpm)!=int or not 70<=bpm<=200 or key not in ("A major","F# minor"):
        raise ValueError("Supported: bpm 70–200, A major or F# minor")
    if ("sections" in doc)==("lyrics" in doc):
        raise ValueError("Supply either sections or lyrics")
    if "lyrics" in doc:
        text=string(doc["lyrics"])
        groups=sections(text)
    else:
        if not isinstance(doc["sections"],list) or not doc["sections"]:
            raise ValueError("Empty sections")
        groups=[]
        chunks=[]
        for section in doc["sections"]:
            part=section["part"]
            if part not in PARTS:
                raise ValueError(f"Unsupported part {part}")
            verse=string(section["lyrics"]).rstrip("\r\n")
            chunks.append(f"[{part}]\n"+verse)
            lines=[x for x in verse.splitlines() if x.strip()]
            chords=section.get("chords","auto")
            if chords=="auto":
                chords=[]
            elif not isinstance(chords,list) or not chords or len(chords)>2*len(lines) or any(c not in CHORDS for c in chords):
                raise ValueError("Invalid chord list. Available: "+", ".join(CHORDS))
            for i in range(0,len(lines),4):
                offset=2*i % len(chords) if chords else 0
                groups.append(dict(part=part,lines=lines[i:i+4],mood=section.get("mood"),
                    emotion=section.get("emotion",""),chords=chords[offset:]+chords[:offset]))
        text="\n\n".join(chunks)
    request=validate(dict(mode="manual",text=text,style=style,render=render))
    if sum(len(g["lines"]) for g in groups)>64:
        raise ValueError("Maximum 64 lyric lines")
    for group in groups:
        mood=group.get("mood")
        if not mood or mood=="auto":
            mood=group.get("emotion")
            if mood not in LOOPS:
                mood={"Verse":"intimate","Pre-Chorus":"tense","Chorus":"lift","Bridge":"wistful","Outro":"resolve"}[group["part"]]
        if mood not in LOOPS:
            raise ValueError("Unsupported mood")
        group["mood"]=mood
    profile=resolve_voice(doc.get("author"),direction.get("voice","auto"))
    sound=[genre] if genre!="auto" else []
    for item in (direction.get("mood",[]),direction.get("vocal",[]) if profile=="original" else [],doc.get("sound",[])):
        sound.extend(map(string,item if isinstance(item,list) else [item]))
    for k,v in doc.get("arrangement",{}).items():
        sound.append(f"{k}: {string(v)}")
    for g in groups:
        if g.get("emotion"):
            sound.append(g["part"]+": "+string(g["emotion"]))
    song=dict(title=title,source="agent",author=string(doc.get("author","unknown")),model=doc.get("model",""),
        mode="manual",style=style,bpm=bpm,key=key,intent=string(doc.get("concept",title)),
        sound=", ".join(dict.fromkeys(sound)) or "Expressive Korean lead, dynamic chorus",
        original=text,sections=groups)
    if profile!="original":
        song.update(voice=profile,voice_name=VOICES[profile]["name"],voice_tone=VOICES[profile]["tone"])
    if arrange(song)["duration"]>390:
        raise ValueError("Please shorten the song or increase bpm")
    request["agent_song"]=song
    return request
