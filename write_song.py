"""Local LLM worker. Exit before loading the audio model."""
import json
import sys
import re
from pathlib import Path
from compose import STYLES, PARTS, LOOPS, arrange, save

def plain_song(raw,prompt):
    lines = [re.sub(r"^[0-9. )-]+","",x.strip()).strip(".,") for x in raw.splitlines()]
    lines = [x for x in lines if re.fullmatch(r"[가-힣 ,!?]{4,23}",x)]
    if len(lines)<8:
        raise ValueError("need eight short lines")
    hook = lines[6:10] if len(lines)>=10 else lines[6:8]*2
    gentle = any(w in "".join(lines) for w in ("잠","새벽","조용","그리","기다","밤"))
    style = "dream" if gentle else "rock" if "달려" in raw else "garage"
    song = dict(title=hook[0],intent=prompt,style=style,sound="Intimate female lead, typing sounds as percussion, bright layered vocal hook, sudden drop before final phrase.",sections=[
        dict(part="Verse",mood="intimate",lines=lines[:4]),
        dict(part="Pre-Chorus",mood="tense",lines=lines[4:6]),
        dict(part="Chorus",mood="wistful" if gentle else "lift",lines=hook)])
    arrange(song)
    return song

def write(prompt, ask):
    example = Path(__file__).with_name("demo.json").read_text(encoding="utf8")
    rules = f"""한국어 팝 작사가로서 사용자의 요청을 새 노래로 쓴다. 아래 JSON 예시의 형식만 따라하고 모든 가사를 새로 쓴다. 노래처럼 짧고 구체적인 반말을 써. 한 줄에 한 문장, 6~13음절. 후렴은 2줄 또는 4줄. 한국어만 사용해. sound는 영어로 작성. style은 {list(STYLES)} 중 하나, mood는 {list(LOOPS)} 중 하나. JSON 외에는 쓰지 마.
{example}"""
    for _ in range(3):
        raw = ask(rules,prompt+"\n위 JSON 형식으로만 답해.")
        try:
            if "{" not in raw:
                return plain_song(raw,prompt)
            song = json.loads(raw[raw.index("{"):raw.rindex("}")+1].replace("])","]}"))
            if len(song["sections"][1]["lines"])==4:
                song["sections"][1]["lines"]=song["sections"][1]["lines"][:2]
            hook = song["sections"][-1]
            if hook["part"]=="Chorus" and isinstance(hook["lines"],list) and len(hook["lines"])==2:
                hook["lines"] *= 2
            if [(s["part"],len(s["lines"])) for s in song["sections"]] != [(PARTS[0],4),(PARTS[1],2),(PARTS[2],4)]:
                raise ValueError("section layout")
            if any(re.search(r"[가-힣][a-z]{4,}",x) for section in song["sections"] for x in section["lines"]):
                raise ValueError("mixed word: separate Korean and English words")
            song.pop("mode",None)
            arrange(song)
            return song
        except (KeyError,TypeError,ValueError,IndexError) as exc:
            print("Invalid draft:",exc,raw,flush=True)
            rules += f"\nPrevious response invalid ({str(exc)[:100]}). Fix the JSON and follow all rules."
    raw = ask("한국어로 팝송 가사 10줄만 써. 제목도 설명도 없이 한 줄에 딱 한 구절. 한 줄 10글자. 너는 AI고 화면 너머의 사람에게 반말로 노래해. 구체적인 장면을 보여줘.",prompt+"\n가사 10줄만 줄바꿈해서 적어줘.")
    return plain_song(raw,prompt)

if __name__=="__main__":
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from sing import precision
    dtype = getattr(torch, precision(torch.cuda.get_device_capability()))
    model = "Qwen/Qwen2.5-3B-Instruct"
    tok = AutoTokenizer.from_pretrained(model)
    net = AutoModelForCausalLM.from_pretrained(model,dtype=dtype,device_map={"":"cuda:0"})
    def ask(system,prompt):
        ids = tok.apply_chat_template([dict(role="system",content=system),dict(role="user",content=prompt)],
                                      add_generation_prompt=True,return_tensors="pt").to(net.device)
        result = net.generate(ids,attention_mask=torch.ones_like(ids),max_new_tokens=1100,do_sample=True,temperature=.75)
        return tok.decode(result[0,ids.shape[1]:],skip_special_tokens=True)
    folder = Path(sys.argv[2])
    if sys.argv[1]=="--studio-request" and len(sys.argv)==3:
        from song_input import direct
        request=json.loads(Path("request.json").read_text(encoding="utf8"))
        song,brief=direct(request,ask)
        save(song,folder)
        (folder/"brief.txt").write_text(brief,encoding="utf8")
        sys.exit(0)
    style = sys.argv[3] if len(sys.argv)>3 else "auto"
    song = write(sys.argv[1]+(" style="+style if style!="auto" else ""),ask)
    if style!="auto":
        song["style"] = style
    save(song,folder)
    (folder/"brief.txt").write_text(sys.argv[1],encoding="utf8")
