import unittest
from pathlib import Path
from compose import arrange
from song_input import direct,validate

def request(mode,text):
    return dict(mode=mode,text=text,render="vocal",style="auto")

class InputTest(unittest.TestCase):
    def test_manual(self):
        text="[Verse 1]\n   오늘은 긴 밤\n문을 열면\n너의 기타\n\n[Chorus]\n들려, 지금"
        song,_=direct(request("manual",text), lambda *_:'{"style":"garage","sound":"Soft voice","moods":["tense","lift"]}')
        plan=arrange(song)
        self.assertEqual(plan["lyrics"],text)
        self.assertEqual(len(plan["bars"]),8)
        self.assertEqual(plan["bars"][-1]["mood"],"lift")
        self.assertEqual(plan["bpm"],132)
    def test_broken_direction(self):
        song,_=direct(request("manual","A single line"),lambda *_:"broken")
        self.assertEqual(arrange(song)["lyrics"],"A single line")
    def test_auto(self):
        answers=iter(["소리를 기억하는 고래",Path("demo.json").read_text(encoding="utf8")])
        song,topic=direct(request("auto",""),lambda *_:next(answers))
        self.assertEqual(topic,"소리를 기억하는 고래")
        self.assertEqual(song["mode"],"auto")
    def test_topic(self):
        song,topic=direct(dict(request("topic","나의 별"),style="rock"),lambda *_:Path("demo.json").read_text(encoding="utf8"))
        self.assertEqual(topic,"나의 별")
        self.assertEqual(song["style"],"rock")
    def test_invalid(self):
        for v in [request("manual","[Verse]"),request("manual","x\n"*65),request("topic"," "),request("typo","a")]:
            with self.assertRaises(ValueError):
                validate(v)
