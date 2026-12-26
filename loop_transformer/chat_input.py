"""Chat Completions text validation and message boundaries."""
from tokenizer import MAX_TOKENS


def text_messages(messages):
    if not isinstance(messages, list) or not messages:
        raise ValueError("Supply a nonempty messages array")
    result = []
    for msg in messages:
        if not isinstance(msg, dict) or msg.get("role") not in ("system", "developer", "user", "assistant"):
            raise ValueError("Expected a system, developer, user or assistant message")
        content = msg.get("content")
        if isinstance(content, list):
            if not all(isinstance(p, dict) and p.get("type") == "text" and
                       isinstance(p.get("text"), str) for p in content):
                raise ValueError("Only text parts are supported")
            content = "".join(p["text"] for p in content)
        if not isinstance(content, str):
            raise ValueError("Expected text content")
        result.append((msg["role"], content))
    if messages[-1]["role"] != "user":
        raise ValueError("End the conversation with a user message")
    return result


def encode(messages):
    pieces, spans = [], []
    for role, content in text_messages(messages):
        pieces.extend(("\n" + role + "\n").encode("utf-8"))
        start = len(pieces)
        pieces.extend(content.encode("utf-8"))
        spans.append((start, len(pieces)))
    pieces.extend(b"\nassistant\n")
    if len(pieces) >= MAX_TOKENS:
        raise ValueError(f"Conversation plus output must fit {MAX_TOKENS} tokens")
    return pieces, spans
