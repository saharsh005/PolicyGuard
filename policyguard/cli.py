"""Command-line entry point for PolicyGuard."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .verifier import verify_answer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference")
    parser.add_argument("--answer")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    if args.demo:
        if args.reference is not None or args.answer is not None:
            parser.error("Use --demo alone.")
        path = Path(__file__).resolve().parents[1] / "examples" / "cases.json"
        cases = json.loads(path.read_text(encoding="utf-8"))
    else:
        if not (args.reference or "").strip() or not (args.answer or "").strip():
            parser.error("Provide nonempty --reference and --answer or use --demo.")
        cases = [vars(args)]

    counts = Counter()
    for case in cases:
        results = verify_answer(case["reference"], case["answer"])
        if not results:
            parser.error("No answer claims found.")
        for result in results:
            counts[result.verdict] += 1
            print(f"Claim: {result.claim}\nVerdict: {result.verdict}")
            print(f"Evidence: {result.evidence or 'None'}")
            print(f"Reason: {result.explanation}\n")
    print("Summary:", ", ".join(f"{key}={value}" for key, value in sorted(counts.items())))


if __name__ == "__main__":
    main()
