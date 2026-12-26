"""Lossless word pieces for the untrained transformer. No fitted vocabulary."""
import re

BYTES_PER_PIECE = 16
MAX_TOKENS = 2048


def tokenize(text):
    """Preserve spelling, punctuation and whitespace, splitting only at code points."""
    if not text or text.isspace():
        raise ValueError("Enter a nonblank prompt")
    pieces = []
    for match in re.finditer(r"\w+|\s+|[^\w\s]", text):
        start = match.start()
        used = 0
        for i in range(start, match.end()):
            size = len(text[i].encode("utf-8"))
            if used + size > BYTES_PER_PIECE:
                pieces.append(text[start:i])
                start, used = i, 0
            used += size
        pieces.append(text[start:match.end()])
        if len(pieces) > MAX_TOKENS:
            raise ValueError(f"Maximum {MAX_TOKENS} pieces including spaces. Shorten the prompt")
    return pieces
