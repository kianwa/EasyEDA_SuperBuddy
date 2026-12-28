import asyncio
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from superbuddy.bridge import listen, observe, pack, sockets
from superbuddy.runtime import budget, resource


def sample():
    return dict(type="observation",status="HOLD",target=dict(version="4.1.128",project="proj",doc="test",
                kind="sch",tab="active"),components=3,nets=4,known=["VBUS","GND","3V3"],paths=[],drc=False)


class RuntimeTests(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(budget(None,16)["inference"],"host-only")
        self.assertLess(budget(800*2**20,1)["context"],budget(4096*2**20,8)["context"])
        self.assertEqual(budget(4096*2**20,1)["threads"],1)

    def test_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"EasyEDA_SuperBuddy.eext"
            pack(path)
            with zipfile.ZipFile(path,"a") as arc:
                arc.writestr("extra","wrong")
            with self.assertRaises(ValueError):
                pack(path)

    def test_wrong_document_or_drc_type(self):
        for item in [dict(sample(),drc="true"),dict(sample(),nets=0),dict(sample(),target={})]:
            with self.assertRaises(ValueError):
                observe(item,"proj","test","sch")
        with self.assertRaises(ValueError):
            observe(sample(),"proj","other","sch")

    def test_custom_rails_do_not_fail_identity_or_claim_path_coverage(self):
        custom = dict(sample(),known=[],drc=True)
        result = observe(custom,"proj","test","sch")
        self.assertEqual(result["findings"],["NO_RECOGNIZED_RAIL"])
        with self.assertRaises(ValueError):
            observe(dict(custom,known=["private_net"]),"proj","test","sch")

    def test_local_link(self):
        try:
            resource("link")
        except ValueError:
            self.skipTest("optional pinned transport unavailable")

        async def exercise():
            code = asyncio.get_running_loop().create_future()
            task = asyncio.create_task(listen("proj","test","sch",announce=code.set_result,timeout=5))
            pin = await asyncio.wait_for(code,3)
            with sockets() as (_,connect):
                async with connect("ws://127.0.0.1:49683/superbuddy",proxy=None) as client:
                    await client.send(json.dumps(dict(type="pair",code=pin)))
                    self.assertEqual(json.loads(await client.recv())["doc"],"test")
                    await client.send(json.dumps(sample()))
                    self.assertEqual(json.loads(await client.recv()),dict(type="received"))
            self.assertIn("NATIVE_CHECK_FAILED",(await task)["findings"])
        asyncio.run(exercise())
