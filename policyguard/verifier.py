"""Retrieve by overlap, then require matching ordered assertions."""

import re
from dataclasses import dataclass

from .claim_extractor import extract_claims
from .normalizer import tokens

GENERIC = set("a an the may customer product can must will should do does is are to of with for "
              "and or if only within before after not no without in on by from".split())
NEGATIVE = {"never", "not", "no", "without"}
SUPPORTED = "SUPPORTED"
UNSUPPORTED = "UNSUPPORTED"
PARTIAL = "PARTIALLY_SUPPORTED"


@dataclass(frozen=True)
class ClaimResult:
    claim: str
    verdict: str
    explanation: str
    evidence: str | None
    score: float


def _quantities(words: list[str]) -> list[str]:
    quantities = []
    for i, word in enumerate(words):
        if word[0].isdigit():
            unit = words[i + 1] if i + 1 < len(words) else ""
            if unit in {"day", "week", "month", "hour"} and word != "1":
                unit += "s"
            quantities.append(f"{word} {unit}".strip())
    return quantities


def _difference(claim: list[str], policy: list[str]) -> str:
    """Return the first detectable mismatch, or an empty string for a match."""
    if NEGATIVE.intersection(claim) != NEGATIVE.intersection(policy):
        return "Negation differs between the claim and the policy."
    actual, expected = _quantities(claim), _quantities(policy)
    if actual and expected and actual != expected:
        return f"Quantities differ. Claim has {', '.join(actual)}, policy has {', '.join(expected)}."
    if "only" in policy and "only" not in claim:
        return "The claim omits an explicit policy restriction."
    if {"can", "must", "should"}.intersection(claim) != {"can", "must", "should"}.intersection(policy):
        return "Permission or obligation wording differs."
    extra = list(dict.fromkeys(w for w in claim if w not in policy))
    if extra:
        return "Evidence lacks these claim terms: " + ", ".join(extra) + "."
    if claim != policy:
        return "The claim omits policy wording or changes the order of the relationship."
    return ""


def _check(part: str, sentences: list[str]) -> ClaimResult:
    words = tokens(part)
    terms = set(words) - GENERIC
    best = ClaimResult(part, UNSUPPORTED, "No relevant policy statement found.", None, 0.0)
    for sentence in sentences:
        policy = tokens(sentence)
        shared = terms.intersection(policy)
        if not shared or not any(word.isalpha() for word in shared):
            continue
        score = len(shared) / len(terms)
        reason = _difference(words, policy)
        if not reason:
            return ClaimResult(part, SUPPORTED, "The normalized statement matches the policy.",
                               sentence, score)
        if score > best.score:
            best = ClaimResult(part, UNSUPPORTED, reason, sentence, score)
    return best


def verify_claim(claim: str, reference: str) -> ClaimResult:
    """Try a whole sentence first, then check simple coordinated assertions."""
    sentences = extract_claims(reference)
    whole = _check(claim, sentences)
    if whole.verdict == SUPPORTED:
        return whole
    parts = re.split(r"\s+(?:and|but)\s+", claim, flags=re.I)
    if len(parts) == 1:
        return whole
    # A single label in a coordinated noun phrase is weak evidence.
    results = [_check(part, sentences) if len(tokens(part)) > 1 else
               ClaimResult(part, UNSUPPORTED, "Too short to verify independently.", None, 0.0)
               for part in parts]
    matches = sum(r.verdict == SUPPORTED for r in results)
    if not matches:
        return whole
    verdict = SUPPORTED if matches == len(results) else PARTIAL
    evidence = " ".join(dict.fromkeys(r.evidence for r in results if r.evidence))
    reason = " ".join(f"'{r.claim}' - {r.explanation}" for r in results)
    return ClaimResult(claim, verdict, reason, evidence,
                       sum(r.score for r in results) / len(results))


def verify_answer(reference: str, answer: str) -> list[ClaimResult]:
    """Return one verdict per nonempty answer sentence."""
    return [verify_claim(claim, reference) for claim in extract_claims(answer)]
