import unittest
from score import compile_request, VOICES
from compose import arrange
from song_input import direct

class VoiceTest(unittest.TestCase):
    def test_author_and_override(self):
        doc=dict(title="보컬",lyrics="너는 나의 노래",direction={"vocal":"existing style"})
        for key,profile in VOICES.items():
            song=compile_request(dict(doc,author=profile["name"]))["agent_song"]
            self.assertEqual(song["voice"],key)
            plan=arrange(song)
            self.assertTrue(plan["caption"].startswith(profile["tone"]))
            self.assertNotIn("existing style",plan["caption"])
            web,_=direct(dict(mode="manual",render="vocal",text=doc["lyrics"],style="auto",voice=key),lambda *_:"{}")
            self.assertTrue(arrange(web)["caption"].startswith(profile["tone"]))
        doc["author"]="젬쨩"
        doc["direction"]["voice"]="claudechan"
        song=compile_request(doc)["agent_song"]
        self.assertEqual((song["author"],song["voice"]),("젬쨩","claudechan"))
        doc["direction"]["voice"]="original"
        self.assertIn("existing style",arrange(compile_request(doc)["agent_song"])["caption"])
        doc["direction"]["voice"]="bad"
        with self.assertRaises(ValueError):
            compile_request(doc)
