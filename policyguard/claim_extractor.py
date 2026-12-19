"""Simple sentence boundaries for answers and policies."""

import re


def extract_claims(answer: str) -> list[str]:
    """Keep wording and punctuation while removing list markers."""
    claims = []
    for line in answer.splitlines():
        line = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", line.strip())
        if line.startswith("#") or line.endswith(":"):
            continue
        for sentence in re.split(r"(?<=[.!?;])\s+", line):
            if re.search(r"\w", sentence):
                claims.append(sentence)
    return claims
