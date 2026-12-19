"""Limited surface normalization shared by retrieval and verification."""

import re

FORMS = {"customers": "customer", "products": "product", "days": "day",
         "weeks": "week", "hours": "hour", "months": "month",
         "returns": "return", "receives": "receive"}


SMALL = ("zero one two three four five six seven eight nine ten eleven twelve "
         "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
CARDINALS = {word: i for i, word in enumerate(SMALL)}
CARDINALS.update({word: i * 10 for i, word in enumerate(TENS, 2)})
QUANTITY = re.compile(
    rf"(?<![\w-])(?:({'|'.join(TENS)})(?:-|\s+)({'|'.join(SMALL[1:10])})|({'|'.join(CARDINALS)}))"
    r"(?=\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|dollars?|items?)\b)"
)


def _digits(match: re.Match[str]) -> str:
    """Convert a single cardinal or a tens-and-ones pair before a known unit."""
    tens, ones, single = match.groups()
    if single:
        return str(CARDINALS[single])
    return str(CARDINALS[tens] + CARDINALS[ones])


def tokens(text: str) -> list[str]:
    """Preserve word order, negation, quantities and units."""
    text = text.lower().replace("\u2212", "-").replace("’", "'")
    text = re.sub(r"\b(?:cannot|can't)\b", "can not", text)
    text = text.replace("won't", "will not").replace("n't", " not")
    text = re.sub(r"\bif\s+they\s+provide\b", "with", text)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"\bmay\b(?!\s+not\b)", "can", text)
    text = QUANTITY.sub(_digits, text)
    words = re.findall(r"\d+(?:\.\d+)?|[^\W\d_]+|[$€£₹%+<>=\u2264\u2265\u2260/-]", text)
    return [FORMS.get(word, word) for word in words]
