"""Metacognition M0: deterministic anti-escalation. No model."""
import unittest

from agent.debate.m0 import sizing_probability


class M0(unittest.TestCase):
    def test_equal_probabilities_use_post(self):
        g = sizing_probability(0.55, 0.55, "", [])
        self.assertTrue(g["ok"])
        self.assertFalse(g["anti_escalation"])
        self.assertAlmostEqual(g["sizing_p"], 0.55)

    def test_rise_without_evidence_uses_starting_p(self):
        g = sizing_probability(0.40, 0.80, "the debate felt more confident", [])
        self.assertTrue(g["ok"])
        self.assertTrue(g["anti_escalation"])
        self.assertAlmostEqual(g["sizing_p"], 0.40)

    def test_rise_with_evidence_uses_post(self):
        g = sizing_probability(0.40, 0.80, "new 8-K", ["E8K-1"])
        self.assertTrue(g["ok"])
        self.assertFalse(g["anti_escalation"])
        self.assertAlmostEqual(g["sizing_p"], 0.80)

    def test_fall_uses_post(self):
        g = sizing_probability(0.70, 0.45, "ADV objection stood", [])
        self.assertTrue(g["ok"])
        self.assertAlmostEqual(g["sizing_p"], 0.45)
        self.assertFalse(g["anti_escalation"])

    def test_change_without_reason_rejected(self):
        g = sizing_probability(0.40, 0.50, "  ", [])
        self.assertFalse(g["ok"])
        self.assertIsNone(g["sizing_p"])

    def test_out_of_range_rejected(self):
        self.assertFalse(sizing_probability(1.2, 0.4, "x", [])["ok"])
        self.assertFalse(sizing_probability("nope", 0.4, "x", [])["ok"])


if __name__ == "__main__":
    unittest.main()
