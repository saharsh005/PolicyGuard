# Optional local NLI evaluation

The default CLI and tests still run with standard Python. For the experimental engine use PowerShell from the repo root on an AVX2 CPU. Tested with uv and CPython 3.11.15. Use a fresh environment for initial setup.

```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements-nli.txt
$base='https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/resolve/b95119ce93d3e065de6214e38cd4a97b0f2f2c6d'
foreach ($file in 'config.json','tokenizer.json','onnx/model_quint8_avx2.onnx'){curl.exe -fsSL --retry 2 "$base/$file" -o ".venv/$(Split-Path $file -Leaf)"}

.venv/Scripts/python.exe -m policyguard.cli --engine hybrid --demo
.venv/Scripts/python.exe -m policyguard.cli --engine hybrid --reference "Customers may cancel orders." --answer "Customers are allowed to cancel orders."
.venv/Scripts/python.exe benchmark.py
python -m unittest discover -s tests -v
```

Downloads are needed for setup only. The cached CPU session uses two intra-op threads. The pinned config maps indices 0, 1, 2 to contradiction, entailment and neutral. The model takes the original premise first and the claim component second. Inputs over 512 tokens are rejected.

## Protocol

Commit d70da39 froze evaluation.txt before predictions. Fields are ID, expected initial (S/U/P), reference and claim. Four dev rows are excluded from totals. We fixed a conservative 0.90 threshold before prediction and kept it even though dev1 scored 0.898. All engines missed dev1 and passed dev2–4. Scores are softmax classification scores, not calibrated truth estimates.

Both model engines evaluate every sentence up to --limit (default 8). Above that they prioritize the strongest lexical hit, neighbors, last sentence and remaining ranked hits, including zero-overlap ties. Simple coordinated clauses can inherit subjects. Lists and conditional statements generally stay together. Standalone accepts any entailment at or above threshold per component. All accepted means supported, some means partial, none means unsupported. Neutral alone never implies partial support.

Hybrid also accepts ordered matches and checks other selected evidence even on exact matches. MATCH includes equivalent single fixed durations in identical frames (week = 7 days, day = 24 hours). CONFLICT covers aligned quantity, permission, order or negation changes. UNKNOWN allows semantic evaluation but unresolved quantities or restrictions can block acceptance. Adjacent mandatory wording or strong related contradictory evidence can veto support. The CLI reports the selected relation and rule per component. The baseline uses its own original extraction and verification rules.

## Results on 27 non-dev cases

| Engine | Correct | False S | False U | Correct P out of 3 | Semantic paraphrases out of 6 |
|---|---:|---:|---:|---:|---:|
| Deterministic | 16 | 2 | 8 | 2 | 0 |
| NLI | 20 | 4 | 3 | 3 | 4 |
| Hybrid first run | 24 | 0 | 3 | 3 | 4 |
| Hybrid revised | 25 | 0 | 2 | 3 | 4 |

False S/U count incorrect predictions of that label. Baseline also gave one false P. The semantic subset spans permission through access in file order.

- Baseline missed permission, refund, fee, passive, vocabulary, access, duration and mixed2 as U, both as P, context and conflict as S.
- NLI missed vocabulary, access and duration as U and condition, context, conflict and condition2 as S.
- Hybrid initially missed vocabulary, access and duration as U. After seeing the results we allowed exact fixed-duration equivalence despite model disagreement (contradiction 0.712). Revised results reuse those cases and need independent replication.
- Outside the frozen set, dropping “with a receipt” from “Customers can return items with a receipt.” produced false support at 0.992. A prefix check now blocks dropped trailing qualifiers. The retest returned U. Paraphrased omissions may still escape.

Final local run measured 0.779 s to load including optional imports, median 12.76 ms and p95 17.70 ms across 86 warm sentence pairs including dev, excluding retrieval. Weights occupied 82,823,063 bytes, tokenizer and config 1,356,923 bytes, environment Lib about 129 MB including caches. Times vary by machine.

This small hand-labelled suite cannot establish deployment reliability. The model can confuse roles, restrictions and neutral statements. Adjacent restrictions can concern unrelated policies. Bounded retrieval can omit exceptions, compound splitting is heuristic and numerical alignment is limited. Keep main as the compact submission and treat this branch as a measured follow-up.
