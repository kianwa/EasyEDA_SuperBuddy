"""Pure Python protocol tests; set SUPERBUDDY_RUST and its digest for differential tests."""
import hashlib
import os
from pathlib import Path
import random
import subprocess
import unittest
from unittest.mock import patch

from superbuddy import tidy
from superbuddy.common import ROOT, read


class PadTests(unittest.TestCase):
    def test_untrusted_worker_is_not_started(self):
        with patch.dict(os.environ, SUPERBUDDY_RUST=str(Path(__file__).resolve()),
                        SUPERBUDDY_RUST_SHA256="invalid"), patch("subprocess.run") as run:
            with self.assertRaisesRegex(OSError,"digest mismatch"):
                tidy.optimize(read(ROOT/"examples/layout.json"))
            run.assert_not_called()

    def test_incomplete_or_unrelated_response_fails(self):
        path = Path(__file__).resolve()
        with patch.dict(os.environ, SUPERBUDDY_RUST=str(path),
                        SUPERBUDDY_RUST_SHA256=hashlib.sha256(path.read_bytes()).hexdigest()):
            for response in (b"", b"SBPAD1 stale CLEAR"):
                with patch("subprocess.run",return_value=subprocess.CompletedProcess([],0,response)):
                    with self.assertRaisesRegex(OSError,"clearance response"):
                        tidy.optimize(read(ROOT/"examples/layout.json"))

    def test_pad_order_and_tangency(self):
        # Exercise the selected backend through the same public geometry entry point.
        spec = dict(window_mm=[40,40],clearance_mm=1,keepouts=[],parts={
            "X":dict(at=[20,20],size=[20,20],pads={
                "a":[0,0,2],"b":[3,0,2],"c":[0,0,2]})})
        with self.assertRaisesRegex(ValueError,r"pad gap: X.b / X.a"):
            tidy.geometry(spec)
        spec["parts"]["X"]["pads"]={"a":[0,0,2],"b":[3.001,0,2]}
        self.assertEqual(len(tidy.geometry(spec)[-1]),2)

    if os.getenv("SUPERBUDDY_RUST"):
        def test_real_worker_parity(self):
            rng = random.Random(1854)
            for n in (1, 2, 4, 32, 64, 192):
                rows = [(rng.randrange(1000),rng.randrange(1000),rng.randrange(1,25))
                        for _ in range(n)]
                expected = next(((i,j) for i,(x,y,r) in enumerate(rows)
                                 for j,(a,b,s) in enumerate(rows[:i])
                                 if (x-a)**2+(y-b)**2 <= (r+s+4)**2),None)
                for workers in ("1","4"):
                    with patch.dict(os.environ,SUPERBUDDY_THREADS=workers):
                        self.assertEqual(tidy.rust_gap(rows,4),expected)
            spec = read(ROOT/"examples/layout.json")
            native = tidy.optimize(spec)
            with patch.dict(os.environ):
                del os.environ["SUPERBUDDY_RUST"]
                self.assertEqual(native,tidy.optimize(spec))
