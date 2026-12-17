import unittest

from analyze_blind import ROOT, calculate


class BlindedEvidence(unittest.TestCase):
    def test_closed_wave(self):
        table, report = calculate()
        self.assertEqual((ROOT/"v07-pairs.csv").read_bytes(), table.encode())
        self.assertFalse(report["signal"])
        self.assertEqual(report["discordant_pairs"], 0)
        self.assertEqual(report["removed_claims"], 0)
        self.assertEqual(report["distinct_witness_inputs"], 32)
        self.assertEqual(report["reproduced_outside_bank"], 32)
        for result in report["by_tool"].values():
            self.assertEqual(result["faults_verified"], 16)
            self.assertEqual(result["control_flags"], 0)
            self.assertEqual(result["invalid_controls"] + result["invalid_faults"], 0)
