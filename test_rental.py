import hashlib
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import rental

class RentalTest(unittest.TestCase):
    def test_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"src.tar.gz"
            rental.package(path)
            with tarfile.open(path) as archive:
                self.assertEqual(archive.getnames(),rental.FILES)
                for n in archive.getnames():
                    self.assertFalse(n.startswith(".") or n.endswith(".pem"))

    def test_connection(self):
        line = "ssh -i example.pem -p 22 ubuntu@host"
        self.assertEqual(rental.connection(line),("example.pem","22","ubuntu@host"))
        for bad in (line+"; exit",line.replace("example","../example")):
            with self.assertRaises(ValueError):
                rental.connection(bad)

    def test_receive(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            name = "results/song/cover/test.wav"
            audio = b"binary\x00\r\n"
            digest = hashlib.sha256(audio).hexdigest()
            def download(*args,stdout,**kw):
                stdout.write(audio)
            with patch.object(subprocess,"check_output") as manifest, patch.object(subprocess,"run",side_effect=download) as run:
                manifest.return_value = f"{digest}  {name}\n".encode()
                for _ in range(2):
                    self.assertEqual(rental.receive([], "",folder),{name:digest})
                self.assertEqual(run.call_count,1)
                manifest.return_value = ("0"*64+"  "+name).encode()
                with self.assertRaises(IOError):
                    rental.receive([],"",folder)
                self.assertEqual((folder/name).read_bytes(),audio)
                manifest.return_value = (digest+"  results/../escape").encode()
                with self.assertRaises(ValueError):
                    rental.receive([],"",folder)
