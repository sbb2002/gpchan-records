import json
import tempfile
import unittest
import wave
from pathlib import Path
from compose import arrange, save, LOOPS, STYLES, CHORDS, vlq
from sing import options, precision
from write_song import write

class Test(unittest.TestCase):
    def setUp(self):
        self.raw = Path("demo.json").read_text(encoding="utf8")
        self.song = json.loads(self.raw)

    def test_precision(self):
        self.assertEqual(precision((8,6)), "bfloat16")
        self.assertEqual(precision((7,5)), "float16")
        self.assertEqual(precision((7,0)), "float16")

    def test_retry(self):
        replies = iter(["bad","{}",self.raw])
        self.assertEqual(write("brief",lambda *_:next(replies)),self.song)
        with self.assertRaises(ValueError):
            write("brief",lambda *_:"null")

    def test_styles(self):
        for style in STYLES:
            self.song["style"] = style
            for mood in LOOPS:
                self.song["sections"][0]["mood"] = mood
                plan = arrange(self.song)
                self.assertEqual(len(plan["bars"]),20)
                self.assertTrue(all(b["chord"] in CHORDS for b in plan["bars"]))
                self.assertEqual(plan["bars"][0]["chord"],LOOPS[mood].split()[0])

    def test_injection(self):
        self.song["sections"][1]["lines"][0] = "hi\n[Outro]"
        with self.assertRaises(ValueError):
            arrange(self.song)

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"demo"
            save(self.song,folder)
            with self.assertRaises(FileExistsError):
                save(self.song,folder)
            a = options(folder,"cover",.55)
            b = options(folder,"text2music",.55)
            self.assertNotIn("src_audio",b)
            self.assertEqual(a["lyrics"],b["lyrics"])
            with wave.open(a["src_audio"]) as f:
                self.assertAlmostEqual(f.getnframes()/f.getframerate(),20*240/132,places=4)
                self.assertGreater(len(set(f.readframes(10000))),100)
            mid = (folder/"guide.mid").read_bytes()
            self.assertEqual(mid[:4],b"MThd")
            self.assertEqual(len(mid)-22,int.from_bytes(mid[18:22],"big"))
            self.assertEqual(vlq(480),bytes([131,96]))
            pos = 22
            ticks = 0
            while pos<len(mid):
                delta = 0
                while True:
                    byte = mid[pos]
                    pos += 1
                    delta = delta*128+(byte&127)
                    if byte<128:
                        break
                ticks += delta
                status = mid[pos]
                pos += 3+mid[pos+2] if status==255 else 2 if status>>4==12 else 3
            self.assertEqual(ticks,20*4*480)
            self.assertEqual(pos,len(mid))
