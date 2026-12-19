<a id="top"></a>
<div align="center">

# PolicyGuard

**Check each claim in an AI support answer against the policy and see the evidence behind the verdict.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Default engine](https://img.shields.io/badge/Default-Standard_library-2563eb)
![Optional model](https://img.shields.io/badge/Optional-MiniLM_ONNX-7651c9)
![Tests](https://img.shields.io/badge/unittest-31_passing-238636)

[Quick start](#quick-start) · [Demo](#demo) · [System design](#system-design) · [Testing](#testing) · [Limits and roadmap](#limits-and-roadmap)

</div>

---

A support assistant might quote a 30-day return window correctly and then promise a free replacement. PolicyGuard keeps the sentence together, checks the two promises separately and shows which part the policy supports.

<table>
<tr>
<td align="center" width="25%"><b>Claim extraction</b><br>Sentences and bullets</td>
<td align="center" width="25%"><b>Evidence</b><br>Original policy text</td>
<td align="center" width="25%"><b>Factual checks</b><br>Quantities and restrictions</td>
<td align="center" width="25%"><b>Local inference</b><br>Optional CPU model</td>
</tr>
</table>

## Quick start

From the repository root, run the three bundled examples with Python 3.10+. The default engine uses only the standard library.

```powershell
python -m policyguard.cli --demo
```

Try changing a shipping deadline in a customer answer.

```powershell
python -m policyguard.cli --reference "Shipping takes 3 days." --answer "Shipping takes 7 days."
```

```text
Claim: Shipping takes 7 days.
Verdict: UNSUPPORTED
Evidence: Shipping takes 3 days.
Reason: Quantities differ. Claim has 7 days, policy has 3 days.

Summary: UNSUPPORTED=1
```

<details>
<summary><b>Optional hybrid engine on Windows</b></summary>

On the `experiment/hybrid-nli` branch, follow the [one-time setup](EXPERIMENT.md) for Python 3.11, an AVX2 CPU and the quantized MiniLM model. After setup, inference runs locally without an API key.

```powershell
.venv\Scripts\python.exe -m policyguard.cli --demo --engine hybrid
.venv\Scripts\python.exe -m policyguard.cli --engine hybrid --reference "Customers receive refunds." --answer "Buyers are reimbursed."
```

The second command returned `SUPPORTED` with an entailment score of 0.992. The deterministic engine rejected this paraphrase because the wording differed.

</details>

<details>
<summary><b>Use the deterministic Python API</b></summary>

```python
from policyguard import verify_answer, verify_claim

policy = "Shipping takes 3 days."
for result in verify_answer(policy, "Shipping takes 3 days. Delivery is free."):
    print(result.claim, result.verdict, result.evidence, result.explanation)

print(verify_claim("Shipping takes 7 days.", policy).verdict)
```

A blank answer returns an empty list. A blank reference provides no support. The CLI rejects blank inputs.

</details>

## Demo

Both engines produced these verdicts for the [three bundled cases](examples/cases.json).

| Answer | Verdict | Why |
| --- | --- | --- |
| Return unused products within 30 days of purchase with the original receipt | `SUPPORTED` | The deadline and receipt requirement match. |
| Receive a full refund and free replacement for every returned product | `UNSUPPORTED` | The policy establishes neither benefit. |
| Return unused products within 30 days of purchase and receive a free replacement | `PARTIALLY_SUPPORTED` | The return window is supported. The replacement promise lacks evidence. |

`UNSUPPORTED` covers both contradictions and insufficient evidence. Read the explanation to distinguish them. Partial support requires at least one supported component and one unsupported component.

[Back to top](#top)

## System design

PolicyGuard checks consistency with the supplied reference. The reference itself may be incomplete or incorrect.

```mermaid
flowchart TD
    A[AI answer] --> B[Extract claims]
    P[Policy] --> C[Extract evidence sentences]
    B --> D{Selected engine}
    C --> D
    D -->|Default| E[Rank by token coverage]
    E --> F[Compare ordered facts and clauses]
    D -->|Hybrid| G[Select evidence per component]
    G --> H[MiniLM inference]
    G --> I[Check facts and restrictions]
    H --> J[Combine decisions and check context]
    I --> J
    F --> K[Verdict, evidence and explanation]
    J --> K
```

### Verification decisions

| Decision | Deterministic | Hybrid |
| --- | --- | --- |
| Find evidence | Rank by the fraction of distinct meaningful claim tokens found in a policy sentence. | Evaluate all sentences up to `--limit` (default 8). Above that, prioritize lexical matches, neighbors and fallback sentences. |
| Recognize support | Require an ordered match after normalization. Full vocabulary overlap can still hide reversed roles. | Accept a factual match or entailment at 0.90 or higher, subject to factual and context checks. |
| Handle mixed claims | Try simple clauses after a whole-sentence mismatch. | Evaluate selected components separately and restore simple shared subjects. |
| Interpret scores | Coverage measures shared vocabulary. | Natural Language Inference (NLI) scores describe model classifications. Neither score guarantees correctness. |

**Why retain factual checks?** The model gave “Customers can return items” an entailment score of 0.991 against “Customers can return items only with a receipt.” The hybrid engine flagged the missing restriction and returned `UNSUPPORTED`.

<details>
<summary><b>Written numbers and units</b></summary>

Both inputs use the same rules for English cardinals from zero through ninety-nine, including “twenty one” and “twenty-one”. A recognized unit must follow directly. Supported units include seconds, minutes, hours, days, weeks, months, years, dollars and items in singular or plural form.

“Five days” matches “5 days”. Standalone words, ordinals, hundreds and written fractions or decimals fall outside this conversion. The hybrid engine can also compare a single fixed duration in weeks, days or hours when the surrounding wording matches.

</details>

### Project structure

| File | Responsibility |
| --- | --- |
| [claim_extractor.py](policyguard/claim_extractor.py) | Split sentences and list items while retaining claim wording. |
| [normalizer.py](policyguard/normalizer.py) | Normalize contractions, selected forms and quantities. |
| [verifier.py](policyguard/verifier.py) | Rank evidence and produce deterministic results. |
| [hybrid.py](policyguard/hybrid.py) | Load the optional CPU model once and combine inference with factual checks. |
| [cli.py](policyguard/cli.py) | Accept inputs and print verdicts, evidence, reasons and counts. |
| [benchmark.py](benchmark.py) | Compare three engines on the [labelled cases](evaluation.txt). |

[Back to top](#top)

## Testing

Run the unit suite with standard Python. The eight hybrid tests use controlled predictions, so the full suite runs without downloading model weights.

```powershell
python -m unittest discover -s tests -v
```

**31 tests passed** across [23 deterministic tests](tests/test_verifier.py) and [8 hybrid tests](tests/test_hybrid.py). To reproduce the separate comparison with live local inference, complete the optional setup and run the benchmark.

```powershell
.venv\Scripts\python.exe benchmark.py
```

| Engine | Correct verdicts | False approvals | Correct partial verdicts |
| --- | ---: | ---: | ---: |
| Deterministic | 16/27 | 2 | 2/3 |
| Standalone NLI | 20/27 | 4 | 3/3 |
| Hybrid, first run | 24/27 | 0 | 3/3 |
| Hybrid, revised | 25/27 | 0 | 3/3 |

Four calibration cases are excluded. The revised duration rule was developed after reviewing a failure on these same 27 cases. The results describe this small comparison and need independent validation. See the [experiment report](EXPERIMENT.md) for errors, timing and disk usage.

## Limits and roadmap

| Observed limitation | Next step |
| --- | --- |
| The baseline rejected “7 days” against “one week”. | Test more duration expressions, including business days and calendar days. |
| The hybrid engine rejected “Membership is required for entry” against “Only members can enter”. The entailment score of 0.874 fell below the threshold. | Evaluate thresholds on a larger independent set and track false approvals. |
| Simple clause splitting can lose shared conditions. Bounded retrieval can miss distant exceptions. | Add policies with multiple exceptions and check which evidence the engine retrieved. |

PolicyGuard checks claims that appear in an answer. It does not audit every fact the answer omitted.

[Back to top](#top)
