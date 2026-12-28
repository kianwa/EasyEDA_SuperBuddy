import copy
import unittest

from superbuddy.common import ROOT, read
from superbuddy.evaluation import cases, fixture, reconcile, training
from superbuddy.intent import guard
from superbuddy.runtime import archive_name, health_summary


class ModelTests(unittest.TestCase):
    def test_reconcile_disagreement_even_two_to_one(self):
        case = cases()[0]
        p = fixture(case)
        decision,issues = reconcile(case["text"],[p,p,dict(p,continuous_A=3)])
        self.assertEqual(issues,["continuous_A"])
        self.assertEqual(decision["tool"],"clarify")
        self.assertTrue(guard(case["text"],decision))

    def test_reject_leakage_and_unreviewed_data(self):
        sample = read(ROOT/"examples/reviewed.json")
        self.assertTrue(training(sample))
        with self.assertRaises(ValueError):
            training([dict(sample[0],review="pending")])
        copied = copy.deepcopy(sample[0])
        case = cases()[0]
        copied.update(text=case["text"],accept=fixture(case))
        with self.assertRaisesRegex(ValueError,"overlap"):
            training([copied])

    def test_inversion_loss_and_scope(self):
        case = cases()[0]
        text = case["text"].replace("peak 7","peak 3")
        self.assertIn("OUTSIDE_SCREEN_OR_REVERSED_RATINGS",guard(text,dict(fixture(case),peak_A=3)))
        self.assertIn("OUTSIDE_PASSIVE_BRIDGE",guard(case["text"]+" add a buck converter",fixture(case)))
        self.assertIn("RANGE_OR_SIGN",guard(case["text"].replace("12 V","- 12 V"),fixture(case)))

    def test_detect_multiple_windows_without_leaking_metadata(self):
        w = {"context":{"projectName":"private-title"},"connectorVersion":"1.23"}
        sample = dict(found=dict(raw=dict(service="easyeda-agent",status="ok",windows=[w,w])))
        out = health_summary(sample)
        self.assertEqual(out["windows"],2)
        self.assertNotIn("private-title",str(out))
        self.assertEqual(out["status"],"HOLD")

    def test_platform_triage(self):
        self.assertEqual(archive_name("Windows","AMD64"),"win-x64.zip")
        self.assertEqual(archive_name("Darwin","arm64"),"darwin-arm64.tar.gz")
        self.assertEqual(archive_name("Linux","aarch64"),"linux-arm64.tar.xz")
        self.assertIsNone(archive_name("Linux","mips"))
