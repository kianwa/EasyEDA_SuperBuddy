from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from deploy import EXTENSION, NAME, destinations, install, payload, retirement
from superbuddy.common import canonical, read
from superbuddy.runtime import resource


class DeploymentTests(unittest.TestCase):
    def test_upgrade_does_not_move_same_version_or_bad_manifest(self):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t).resolve()/NAME
            install(dest,payload())
            with self.assertRaisesRegex(ValueError,"not an older version"):
                retirement(dest,upgrade=True)
            marker = dest/"installed.json"
            marker.write_bytes(canonical(dict(read(marker),sha256="incorrect")))
            with self.assertRaisesRegex(ValueError,"invalid installation manifest"):
                retirement(dest)
            self.assertTrue((dest/"SKILL.md").is_file())

    def test_installer_refuses_local_change(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()/"AI Skills"
            dest = destinations(explicit=root)["custom"]
            self.assertEqual(dest,root/NAME)
            files = payload()
            self.assertEqual(install(dest,files),"installed")
            self.assertEqual(install(dest,files),"verified")
            note = dest/"examples/host.json"
            note.write_text("changed by user",encoding="utf8")
            with self.assertRaisesRegex(ValueError,"different"):
                install(dest,files)
            self.assertEqual(note.read_text(encoding="utf8"),"changed by user")

    def test_no_silent_download_or_unverified_dependency(self):
        with tempfile.TemporaryDirectory() as t, patch("superbuddy.runtime.cache",return_value=Path(t)), \
                patch("superbuddy.runtime.urlopen") as fetch:
            with self.assertRaisesRegex(ValueError,"missing"):
                resource("link")
            fetch.assert_not_called()
            fetch.return_value.__enter__.return_value.read.return_value = b"unexpected"
            with self.assertRaisesRegex(ValueError,"digest"):
                resource("link",True)
            self.assertFalse(list(Path(t).iterdir()))

    def test_compatible_archives_still_require_original_digest(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            dest = root/NAME
            original = payload()
            install(dest,original)
            alternate = root/"other.eext"
            with zipfile.ZipFile(dest/EXTENSION) as src,zipfile.ZipFile(alternate,"x") as target:
                for k in src.namelist():
                    target.writestr(k,src.read(k))
            other = {**original,EXTENSION:alternate.read_bytes()}
            self.assertEqual(install(dest,other,check=True),"verified")
            (dest/EXTENSION).write_bytes(other[EXTENSION])
            with self.assertRaisesRegex(ValueError,"different"):
                install(dest,original,check=True)
