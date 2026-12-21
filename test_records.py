from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import records
from compose import arrange
from rental import ROOT, checksum
from score import compile_request,load_score

DRAFT=ROOT/"examples/song.yaml"

class TestAgent(unittest.TestCase):
    def test_example(self):
        request=compile_request(load_score(DRAFT.read_bytes()))
        plan=arrange(request["agent_song"])
        self.assertEqual(plan["bpm"],132)
        self.assertEqual(plan["lyrics"],request["text"])
        self.assertEqual([bar["chord"] for bar in plan["bars"][-4:]],["Dmaj7","E","C#m7","F#m7"])

    def test_worker_without_models(self):
        doc=dict(title="오직 한 줄",lyrics="  내가 쓴 노랫말!\n",direction={"key":"F# minor","bpm":120})
        request=compile_request(doc)
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            (work/"request.json").write_text(json.dumps(request))
            subprocess.run([sys.executable,"-S",str(ROOT/"compose.py"),"--agent","song"],cwd=work,check=True)
            plan=json.loads((work/"song/plan.json").read_text(encoding="utf8"))
            self.assertEqual(plan["lyrics"],doc["lyrics"])
            self.assertEqual(plan["key"],"F# minor")
            self.assertTrue((work/"song/guide.wav").exists())

    def test_invalid(self):
        for raw in (b"title: A\ntitle: B", b"title: !!python/object:os.system {}"):
            with self.assertRaises(ValueError):
                load_score(raw)
        for doc in (dict(lyrics="hi",sections=[]),dict(lyrics="hi",direction={"bpm":0}),
                    dict(sections=[dict(part="Verse",lyrics="hi",chords=["xxx"])])):
            with self.assertRaises(ValueError):
                compile_request(dict(title="hello",**doc))

    def test_integrity(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(records,"RUNS",Path(tmp)):
            tag="a10-20261221-000000-aaaaaa"
            folder=Path(tmp)/tag
            folder.mkdir()
            name="results/song/vocal/test.wav"
            wav=folder/name
            wav.parent.mkdir(parents=True)
            wav.write_bytes(b"data")
            (folder/"request.json").write_text('{"render":"vocal"}')
            (folder/"verified.json").write_text(json.dumps({name:checksum(wav)}))
            with self.assertRaisesRegex(ValueError,"Missing"):
                records.verify(tag)
            wav.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError,"Invalid local"):
                records.verify(tag)
