"""Model-independent checks with controlled classifier outputs."""
import unittest

from policyguard.hybrid import candidates, components, facts, verify


def confident(evidence, claim):
    return "entailment", .999


class HybridTests(unittest.TestCase):
    def test_no_overlap(self):
        self.assertEqual(verify("Purchasers obtain reimbursement.", "Buyers receive refunds.",
                                confident).verdict, "SUPPORTED")

    def test_numeric_veto(self):
        for value in ("7 days", "5 hours", "5.5 days", "-5 days", "<5 days"):
            self.assertEqual(verify("Delivery takes 5 days.", f"Delivery takes {value}.",
                                    confident).verdict, "UNSUPPORTED")

    def test_fixed_duration(self):
        self.assertEqual(facts("Wait one week.", "Wait 7 days.")[0], "MATCH")
        self.assertNotEqual(facts("Wait one month.", "Wait 30 days.")[0], "MATCH")

    def test_context(self):
        self.assertEqual(verify("Members can enter with identification.",
                                "Members can enter.", confident).verdict, "UNSUPPORTED")
        for extra in ("A receipt is required.", "Returns are not allowed."):
            self.assertEqual(verify("Returns are allowed. " + extra, "Returns are allowed.",
                                    confident).verdict, "UNSUPPORTED")

    def test_neutral(self):
        result = verify("Pets are welcome.", "Coffee is free.", lambda a, b: ("neutral", .99))
        self.assertEqual(result.verdict, "UNSUPPORTED")

    def test_components(self):
        self.assertEqual(components("Bring ID and a receipt."), ["Bring ID and a receipt."])
        self.assertEqual(components("Members earn points and receive gifts.")[1],
                         "Members receive gifts.")
        result = verify("Members earn points.", "Members earn points and receive gifts.",
                        lambda a, b: ("neutral", .98))
        self.assertEqual(result.verdict, "PARTIALLY_SUPPORTED")

    def test_limit(self):
        self.assertEqual(candidates(["Other."] * 9 + ["Parking."], "Parking.", 2), [9, 8])

    def test_uncertain(self):
        self.assertEqual(verify("Pets welcome.", "Animals allowed.",
                                lambda a, b: ("entailment", .89)).verdict, "UNSUPPORTED")
