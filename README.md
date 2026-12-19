# PolicyGuard

For the optional CPU NLI branch, setup and measured comparisons see [EXPERIMENT.md](EXPERIMENT.md).

A support assistant can quote a return window correctly and still promise an invented benefit. PolicyGuard checks each answer sentence against a supplied policy and shows the evidence behind its verdict. It checks consistency with that document, which may itself be wrong.

## Run locally

Use Python 3.10+ from the repository root. Only the standard library is required.

```sh
python -m policyguard.cli --reference "Shipping takes 3 days." --answer "Shipping takes 7 days."
python -m policyguard.cli --demo
python -m unittest discover -s tests -v
```

The first command prints

```text
Claim: Shipping takes 7 days.
Verdict: UNSUPPORTED
Evidence: Shipping takes 3 days.
Reason: Quantities differ. Claim has 7 days, policy has 3 days.

Summary: UNSUPPORTED=1
```

The demo runs the three cases in `examples/cases.json`. Python callers can import `verify_answer(reference, answer)` or `verify_claim(claim, reference)` from `policyguard`. A blank answer yields an empty list. A blank reference provides no support. The CLI rejects blank inputs.

## How it works

1. Split sentences and list items while preserving decimals and original claim wording.
2. Normalize case, punctuation, contractions and a few equivalent forms. For example, “if they provide” becomes “with”. Explicit deadline anchors such as 'of purchase' must match.
3. Rank policy sentences by the fraction of distinct meaningful claim tokens they contain. Generic terms such as “customers” and “products” are excluded. At least one shared alphabetic content word is required. The API score measures coverage, never confidence.
4. Require identical ordered normalized tokens for SUPPORTED. Explain mismatches such as different quantities, negation or omitted restrictions. Even a score of 1 can hide reversed roles.
5. If the full claim fails, check simple parts joined by “and” or “but” separately. Single-token parts cannot establish support. Matching some parts gives PARTIALLY_SUPPORTED, matching all gives SUPPORTED. For these results the score averages part coverage. Otherwise return UNSUPPORTED with the closest whole-sentence evidence if available.

## Written quantities

Both inputs use the same rules for English cardinals from zero through ninety-nine, including “twenty one” and “twenty-one”. A number must directly precede a recognized unit in singular or plural form (seconds, minutes, hours, days, weeks, months, years, dollars or items). “Five days” therefore matches “5 days”. Words like “someone” and “one-time” stay intact during number conversion.

Standalone number words, hundreds, ordinals and written fractions or decimals are outside this rule. Numeric signs, decimal values and comparison symbols still matter.

## Limits

These deterministic rules favor conservative decisions. Lexical similarity cannot establish semantic entailment. UNSUPPORTED includes contradictions and insufficient evidence.

In manual testing, “Delivery takes 7 days.” received UNSUPPORTED against “Delivery takes one week.” The checker recognized “one” as 1 but compared “7 days” with “1 week” directly. It does not convert between units.

Complex paraphrases, implicit facts, shared subjects, contextual contradictions and reasoning across sentences can also fail. A matching sentence can hide an exception elsewhere. The checker can flag omitted wording within a claim but does not audit the answer for every missing policy fact.

Splitting on conjunctions can mistake multiword labels for complete assertions. Punctuation and symbols can be lost, especially in unfamiliar numeric formats. Positive 'may' is treated as 'can', which can confuse possibility with permission. Reasons describe the first detected difference and can miss other differences. Quantity descriptions use the next token as a possible unit.

With more time I would test exact duration conversions such as weeks to days while keeping business days distinct from calendar days.
