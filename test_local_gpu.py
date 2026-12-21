import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import local_gpu
import records
import webstudio
from score import compile_request


class LocalTest(unittest.TestCase):
    def test_destination(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,GPCHAN_BACKEND="auto"):
            root=Path(tmp)
            self.assertTrue(local_gpu.use_local(root))
            (root/".portfw").touch()
            self.assertFalse(local_gpu.use_local(root))
            self.assertTrue(local_gpu.use_local(root,"gpu-20261221-123456-abcdef"))
            os.environ["GPCHAN_BACKEND"]="local"
            self.assertTrue(local_gpu.use_local(root))

    def test_offline_worker(self):
        real_stage=local_gpu.stage
        called=[]
        def fake(run, name, command):
            called.append(name)
            if name=="lyrics":
                return real_stage(run,name,command)
            if name=="vocal":
                import shutil
                source=run/"results/song"
                (source/name).mkdir()
                shutil.copyfile(source/"guide.wav",source/name/"test.wav")
                (source/name/"test.params.json").write_text("{}")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            runs=root/"runs"
            with patch.object(local_gpu,"ROOT",root),patch.object(local_gpu,"ACE",root/"ACE"),patch.object(local_gpu,"stage",fake),patch.object(records,"RUNS",runs),patch.object(webstudio,"RUNS",runs),patch.object(webstudio,"ROOT",root):
                (root/"compose.py").write_bytes(Path("compose.py").read_bytes())
                local_gpu.generate(compile_request(dict(title="local",lyrics="어제의 바다")))
                tag=next(runs.iterdir()).name
                self.assertEqual(["setup","lyrics","vocal"],called)
                self.assertEqual(tag,webstudio.library()[0][0]["tag"])
                report=records.verify(tag,export=True)
                self.assertTrue(Path(report["folder"],"가사.txt").exists())
                local_gpu.generate(None,resume=tag)
                self.assertEqual(called.count("vocal"),1)
