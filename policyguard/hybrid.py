"""Experimental CPU inference. The baseline never imports this module."""

import json
import re
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from .claim_extractor import extract_claims
from .normalizer import tokens
from .verifier import ClaimResult, GENERIC, PARTIAL, SUPPORTED, UNSUPPORTED

LIMIT = 8
THRESHOLD = 0.90
ROOT = Path(__file__).resolve().parents[1] / ".venv"


@lru_cache(maxsize=1)
def predictor():
    """Load the tokenizer and one CPU session once per process."""
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    labels = json.loads((ROOT / "config.json").read_text())["id2label"]
    if labels != {"0": "contradiction", "1": "entailment", "2": "neutral"}:
        raise ValueError("Unexpected NLI label mapping")
    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(ROOT / "model_quint8_avx2.onnx"), options,
                                   providers=["CPUExecutionProvider"])

    def predict(premise, hypothesis):
        encoded = tokenizer.encode(premise, hypothesis)
        if len(encoded.ids) > 512:
            raise ValueError("NLI input exceeds 512 tokens. Use shorter evidence or claims.")
        inputs = {"input_ids": encoded.ids, "attention_mask": encoded.attention_mask,
                  "token_type_ids": encoded.type_ids}
        feed = {i.name: np.array([inputs[i.name]], dtype=np.int64) for i in session.get_inputs()}
        logits = session.run(None, feed)[0][0]
        weights = np.exp(logits - logits.max())
        return labels[str(logits.argmax())], float(weights.max() / weights.sum())

    return predict


def candidates(sentences, part, limit):
    if len(sentences) <= limit:
        return list(range(len(sentences)))
    terms = set(tokens(part)) - GENERIC
    ranked = sorted(range(len(sentences)),
                    key=lambda i: -len(terms.intersection(tokens(sentences[i]))))
    # Reserve room for the strongest hit's neighbors and a lexical fallback.
    best = ranked[0]
    order = [best, best + 1, best - 1, len(sentences) - 1] + ranked
    return [i for i in dict.fromkeys(order) if 0 <= i < len(sentences)][:limit]


def components(claim):
    """Split explicit subjects and simple shared-subject verb phrases only."""
    if re.search(r"\b(if|unless|only|when|without|not|cannot|must)\b", claim, re.I):
        return [claim]
    parts = re.split(r"\s+(?:and|but)\s+", claim, maxsplit=1, flags=re.I)
    if len(parts) == 2 and len(parts[0].split()) >= 3:
        left, right = parts
        if re.match(r"\w+\s+(?:\w+s|is|are|can|may)\s+|(?:the|a)\s+\w+\s+\w+", right):
            return parts
        if re.match(r"(?:receive|get|earn|pay|return|cancel|request|collect)\b", right, re.I):
            subject = re.match(r"(?:(?:the|a) )?\w+(?: (?:can|may))?\b", left, re.I)
            if subject:
                return [left, subject.group() + " " + right]
    return [claim]


SCALE = {"week": 168, "day": 24, "hour": 1}


def quantities(words):
    result = []
    for i, word in enumerate(words):
        if word[0].isdigit():
            unit = words[i+1] if i+1 < len(words) else ""
            start = i
            while start and words[start-1] in "+-$£€₹":
                start -= 1
            prefix = "".join(words[start:i])
            value = Decimal(word) * SCALE.get(unit, 1)
            result.append((prefix, value, "hour" if unit in SCALE else unit))
    return result


def facts(evidence, part):
    """Only assert explicit conflicts when the surrounding statement aligns."""
    a, b = tokens(evidence), tokens(part)
    if a == b:
        return "MATCH", ""
    if a[:len(b)] == b and a[len(b):len(b)+1] in (["with"], ["without"], ["unless"], ["if"]):
        return "UNKNOWN", "claim drops a trailing policy qualifier"
    for group in ({"not", "never", "no"}, {"before", "after"}, {"must", "can"}):
        if ([w for w in a if w not in group] == [w for w in b if w not in group]
                and group.intersection(a) != group.intersection(b)):
            return "CONFLICT", "negation, ordering or permission differs"
    qa, qb = quantities(a), quantities(b)
    # Only substitute a single fixed duration with otherwise identical wording.
    if len(qa) == 1 and qa == qb and qa[0][2] == "hour":
        def duration_frame(words):
            return re.sub(r"\b\d+(?:\.\d+)? (week|day|hour)\b", "#", " ".join(words))
        if duration_frame(a) == duration_frame(b):
            return "MATCH", ""
    if qa != qb:
        def skeleton(words):
            return [w for w in words if not w[0].isdigit() and w not in SCALE]
        if qa and qb and skeleton(a) == skeleton(b):
            return "CONFLICT", "different quantities for the same statement"
        return "UNKNOWN", "unresolved quantity or unit"
    if [w for w in a if w in "<>=≤≥≠"] != [w for w in b if w in "<>=≤≥≠"]:
        return "UNKNOWN", "unresolved comparison"
    return "UNKNOWN", ""


def restriction(sentence):
    return re.search(r"\b(only|if|unless|required|requires?|provided that|must)\b",
                     sentence, re.I)


def check_part(sentences, part, predict, hybrid, limit):
    rows = []
    for index in candidates(sentences, part, limit):
        evidence = sentences[index]
        label, score = predict(evidence, part)
        state, reason = facts(evidence, part) if hybrid else ("UNKNOWN", "")
        if hybrid and restriction(evidence) and not restriction(part):
            reason = reason or "possible missing mandatory condition"
        accepted = (state == "MATCH" or label == "entailment" and score >= THRESHOLD)
        rows.append((index, label, score, state, reason, accepted and not reason))
    if not rows:
        return False, "", "No evidence available."
    def rank(row):
        return row[5], row[3] == "MATCH", row[1] == "entailment", row[2]
    best = max(rows, key=rank)
    i, label, score, state, reason, ok = best
    evidence = sentences[i]
    detail = f"{part} [{label} {score:.3f}, {state}]"
    if hybrid and ok:
        for j, other, confidence, status, issue, _ in rows:
            if i == j:
                continue
            adjacent = abs(i-j) == 1
            shared = (set(tokens(sentences[j])) & set(tokens(part))) - GENERIC
            if status == "CONFLICT" or (adjacent and restriction(sentences[j])
                                         and not restriction(part)) or (
                    shared and other == "contradiction" and confidence >= THRESHOLD):
                evidence += " / " + sentences[j]
                reason = f"context veto ({other} {confidence:.3f}): " + (
                    issue or "conflicting reference evidence")
                ok = False
                break
    decision = reason or ("matching ordered wording and equivalent fixed duration"
                          if state == "MATCH" and tokens(evidence) != tokens(part) else
                          "ordered match" if state == "MATCH" else
                          "entailment accepted" if ok else "no entailment above threshold")
    return ok, evidence, detail + " " + decision


def verify(reference, claim, predict, hybrid=True, limit=LIMIT):
    sentences = extract_claims(reference)
    results = [check_part(sentences, p, predict, hybrid, limit) for p in components(claim)]
    count = sum(ok for ok, _, _ in results)
    verdict = SUPPORTED if count == len(results) else PARTIAL if count else UNSUPPORTED
    evidence = " | ".join(e for _, e, _ in results)
    method = "Hybrid" if hybrid else "NLI"
    explanation = method + " - " + "; ".join(d for _, _, d in results)
    return ClaimResult(claim, verdict, explanation, evidence, 0.0)
