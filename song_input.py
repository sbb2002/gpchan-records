"""Studio input policies shared by the local dispatcher and the GPU worker."""
import json
import re
import secrets
from compose import STYLES, LOOPS, PARTS
from write_song import write

def voice_profiles():
    from pathlib import Path
    return json.loads(Path(__file__).with_name("voices.json").read_text(encoding="utf8"))

def validate(data):
    mode = data["mode"]
    if mode not in ("manual","topic","auto") or data["style"] not in ("auto",*STYLES):
        raise ValueError("작사 방식과 스타일을 선택해 주세요.")
    if data["render"] not in ("vocal","text2music","cover","all"):
        raise ValueError("출력 방식을 확인해 주세요.")
    text = data["text"]
    if not isinstance(text,str) or "\0" in text or len(text)>2400:
        raise ValueError("입력은 최대 2,400자입니다.")
    if mode!="auto" and not text.strip():
        raise ValueError("가사나 주제를 입력해 주세요.")
    if mode=="manual":
        lines = [x for x in text.splitlines() if x.strip() and not marker(x)]
        if not 1<=len(lines)<=64:
            raise ValueError("노랫말은 1~64줄로 입력해 주세요.")
    result={k:data[k] for k in ("mode","style","render","text")}
    voice=data.get("voice","original")
    if voice!="original":
        if not isinstance(voice,str) or voice not in voice_profiles():
            raise ValueError("보컬 프로필을 확인해 주세요.")
        result["voice"]=voice
    return result

def marker(x):
    m = re.fullmatch(r"\[(Verse|Pre-Chorus|Chorus|Bridge|Outro|Intro)(?: \d+)?\]",x.strip(),re.I)
    if m:
        return next((p for p in PARTS if p.lower()==m[1].lower()),"Verse")

def sections(text):
    groups = []
    current = None
    for line in text.splitlines():
        tag = marker(line)
        if tag or not line.strip() or current is None or len(current["lines"])==4:
            current = {"part":tag,"lines":[]}
            if not line.strip() or tag:
                continue
        if not current["lines"]:
            groups.append(current)
        current["lines"].append(line)
    for i,g in enumerate(groups):
        g["part"] = g["part"] or ("Verse" if i==0 else "Chorus" if i==len(groups)-1 or i%3==2 else "Pre-Chorus")
    return groups

def direct(request,ask):
    data = validate(request)
    mode, text = data["mode"],data["text"]
    if mode=="auto":
        subject = ask("AI 화자로서 너만의 주제를 하나 골라 구체적인 장면과 감정을 한국어 한 문장으로 적어. 지시나 목록은 쓰지 마.",
                      "지금 어떤 노래를 부르고 싶어? "+secrets.choice(["소리에서 출발해.","처음 본 풍경을 떠올려.","기억 하나를 골라.","아직 오지 않은 일을 상상해."]))
        text = subject.strip()[:300] or "AI의 시선으로 새 노래를 써 줘."
    if mode!="manual":
        song = write(text,ask)
        song.pop("original",None)
    else:
        groups = sections(text)
        answer = ask(f"한국어 가사를 편곡해. JSON만 출력. title은 제목, style은 {list(STYLES)} 중 하나, sound는 보컬 뉘앙스와 악기를 영어로, moods는 {list(LOOPS)} 중 각 구간에 하나씩 총 {len(groups)}개를 순서대로 담은 배열. 가사를 다시 쓰지 마.",json.dumps(groups,ensure_ascii=False))
        try:
            obj = json.loads(answer[answer.index("{"):answer.rindex("}")+1])
            if not isinstance(obj,dict):
                obj = {}
        except ValueError:
            obj = {}
        soft = any(w in text for w in ("눈물","그리","새벽","잠","밤","기억"))
        mood = obj.get("moods")
        for i,g in enumerate(groups):
            value = mood[i] if isinstance(mood,list) and i<len(mood) else None
            fallback = {"Verse":"intimate","Pre-Chorus":"tense","Chorus":"wistful" if soft else "lift","Outro":"resolve"}
            g["mood"] = value if isinstance(value,str) and value in LOOPS else fallback.get(g["part"],"wistful")
        style = obj.get("style")
        def string(k,default):
            v = obj.get(k)
            return v.strip()[:240] if isinstance(v,str) and v.strip() else default
        song = dict(title=string("title",groups[0]["lines"][0][:25]),intent="직접 쓴 가사",original=text,
                    style=style if isinstance(style,str) and style in STYLES else "dream" if soft else "rock",
                    sound=string("sound","Breathy close vocal, soft keys" if soft else "Forward lead vocal, crisp drums"),
                    sections=groups)
    if data["style"]!="auto":
        song["style"]=data["style"]
    song["mode"]=mode
    for name in ("source","voice","voice_name","voice_tone"):
        song.pop(name,None)
    if data.get("voice"):
        profile=voice_profiles()[data["voice"]]
        song.update(voice=data["voice"],voice_name=profile["name"],voice_tone=profile["tone"])
    return song,text
