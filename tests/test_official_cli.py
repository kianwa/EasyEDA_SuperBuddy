import unittest
from unittest.mock import patch

import official_cli as cli


class OfficialCLI(unittest.TestCase):
    def test_changed_document(self):
        with patch.object(cli,"urlopen") as fetch:
            fetch.return_value.__enter__.return_value.read.return_value = b"<main>updated guide</main>"
            self.assertEqual(cli.web_check("cn/api/guide/cli.html")["status"],"CHANGED")

    def test_false_success(self):
        with patch.object(cli.subprocess,"run") as run:
            run.return_value.stdout = b'{"ok":"true","value":{"connected":true}}'
            with self.assertRaises(ValueError):
                cli.query("client","doctor")

    def test_required_parameter_changed(self):
        def respond(exe,*args):
            if args[-1] == "--help":
                return "JLCEDA Pro 4.1.148 --session --class-name --method-name"
            if args[0] == "doctor":
                return {"connected":True,"versionMatch":True}
            return {"visibility":"public","isAsync":False,"returns":{"type":"string"},
                    "params":[{"name":"onlySemantic","type":"boolean","required":True}]}
        with patch.object(cli,"query",respond):
            with self.assertRaisesRegex(ValueError,"signature changed"):
                cli.local_check("client",[])
