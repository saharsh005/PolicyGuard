"""Behavioral checks for the public API and bundled examples."""

import json
import unittest
from pathlib import Path

from policyguard import extract_claims, verify_answer, verify_claim

POLICY = "Customers can return products within 30 days."


class VerificationTests(unittest.TestCase):
    def test_examples(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "cases.json"
        cases = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 3)
        for case in cases:
            with self.subTest(case=case["id"]):
                result, = verify_answer(case["reference"], case["answer"])
                self.assertEqual(result.verdict, case["expected"])
                self.assertTrue(result.explanation)

    def test_adversarial(self):
        cases = [
            ("Access requires code A.", "Access requires code.", "UNSUPPORTED"),
            ("Fee is $5.", "Fee is $\u22125.", "UNSUPPORTED"),
            ("Orders may not ship.", "Orders cannot ship.", "UNSUPPORTED"),
            ("Oak.", "Oak and pine grow nearby.", "UNSUPPORTED"),
            ("Refunds expire within 10 days of purchase.", "Refunds expire within 10 days.", "UNSUPPORTED"),
        ]
        for policy, claim, expected in cases:
            with self.subTest(claim=claim):
                self.assertEqual(verify_claim(claim, policy).verdict, expected)

    def test_number(self):
        result = verify_claim(POLICY.replace("30", "60"), POLICY)
        self.assertEqual(result.verdict, "UNSUPPORTED")
        self.assertIn("30", result.explanation)
        self.assertIn("60", result.explanation)
        self.assertEqual(result.evidence, POLICY)

    def test_unit(self):
        self.assertEqual(verify_claim(POLICY.replace("days", "weeks"), POLICY).verdict,
                         "UNSUPPORTED")

    def test_reassigned_numbers(self):
        policy = "Shipping takes 3 days plus 5 days for processing."
        claim = "Shipping takes 5 days plus 3 days for processing."
        self.assertEqual(verify_claim(claim, policy).verdict, "UNSUPPORTED")

    def test_negation(self):
        negative = POLICY.replace("can", "cannot")
        for claim, policy in [(negative, POLICY), (POLICY, negative)]:
            self.assertEqual(verify_claim(claim, policy).verdict, "UNSUPPORTED")

    def test_contraction(self):
        self.assertEqual(verify_claim("Items can't ship.", "Items cannot ship.").verdict,
                         "SUPPORTED")

    def test_unrelated(self):
        result = verify_claim("The company provides free international shipping.", POLICY)
        self.assertEqual(result.verdict, "UNSUPPORTED")
        self.assertIsNone(result.evidence)

    def test_generic_overlap(self):
        result = verify_claim("Customers can customize products.", POLICY)
        self.assertEqual(result.verdict, "UNSUPPORTED")
        self.assertEqual(result.score, 0)

    def test_benefit(self):
        self.assertEqual(verify_claim("Members receive a replacement.",
                                      "Members receive a refund.").verdict, "UNSUPPORTED")

    def test_added_benefit(self):
        result = verify_claim("Members earn points and receive free shipping.",
                              "Members earn points.")
        self.assertEqual(result.verdict, "PARTIALLY_SUPPORTED")
        self.assertIn("free shipping", result.explanation)

    def test_swapped_roles(self):
        result = verify_claim("Buyers pay sellers.", "Sellers pay buyers.")
        self.assertEqual(result.score, 1)
        self.assertEqual(result.verdict, "UNSUPPORTED")

    def test_missing_condition(self):
        self.assertEqual(verify_claim("Customers can return products.",
                                      "Customers can return products only with the original receipt."
                                      ).verdict, "UNSUPPORTED")

    def test_modality(self):
        self.assertEqual(verify_claim(POLICY.replace("can", "must"), POLICY).verdict,
                         "UNSUPPORTED")
        self.assertEqual(verify_claim(POLICY.replace("can", "may"), POLICY).verdict,
                         "SUPPORTED")

    def test_time_order(self):
        self.assertEqual(verify_claim("Pay before delivery.", "Pay after delivery.").verdict,
                         "UNSUPPORTED")

    def test_multiple(self):
        results = verify_answer("Shipping costs $5. " + POLICY, POLICY + " Shipping costs $6.")
        self.assertEqual([r.verdict for r in results], ["SUPPORTED", "UNSUPPORTED"])
        self.assertEqual(results[1].evidence, "Shipping costs $5.")

    def test_extraction(self):
        self.assertEqual(extract_claims("Terms:\n- Fee is $2.50. Why?\n1. Pay now!\n"),
                         ["Fee is $2.50.", "Why?", "Pay now!"])

    def test_empty_answer(self):
        self.assertEqual(verify_answer(POLICY, "  \n"), [])

    def test_empty_reference(self):
        self.assertEqual(verify_claim(POLICY, "").verdict, "UNSUPPORTED")

    def test_written_quantities(self):
        for written, numeric in [("five days", "5 days"), ("thirty days", "30 days"),
                                 ("twenty-one hours", "21 hours"), ("forty two items", "42 items")]:
            for a, b in [(written, numeric), (numeric, written)]:
                with self.subTest(a=a, b=b):
                    result = verify_claim(f"Limit is {a}.", f"Limit is {b}.")
                    self.assertEqual(result.verdict, "SUPPORTED")

    def test_written_contradictions(self):
        for value in ["6 days", "5 hours", "fifteen days", "-5 days", "5.5 days", "<5 days"]:
            with self.subTest(value=value):
                result = verify_claim(f"Refunds are issued within {value}.",
                                      "Refunds are issued within five days.")
                self.assertEqual(result.verdict, "UNSUPPORTED")

    def test_non_quantity_words(self):
        from policyguard.normalizer import tokens
        self.assertEqual(tokens("Someone gets one one-time pass."),
                         ["someone", "gets", "one", "one", "-", "time", "pass"])

    def test_thousands(self):
        self.assertEqual(verify_claim("Limit is 1,000.", "Limit is 1000.").verdict,
                         "SUPPORTED")
