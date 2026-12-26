"""Terminal client for the local server. No history saved on disk."""
import http.client
import json
import sys


def request(path, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", 8080, timeout=180)
    try:
        if payload is None:
            conn.request("GET", "/v1/" + path)
        else:
            conn.request("POST", "/v1/" + path, json.dumps(payload),
                         {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(json.load(response)["error"]["message"])
        if payload is None:
            return json.load(response)["data"][0]
        text = []
        started = False
        for line in response:
            if line.strip() == b"data: [DONE]":
                if started:
                    print()
                return "".join(text)
            if line.startswith(b"data: "):
                chunk = json.loads(line[6:])
                piece = chunk["choices"][0]["delta"].get("content", "")
                text.append(piece)
                if not started:
                    if not piece.strip():
                        continue
                    started = True
                    print("Model > ", end="", flush=True)
                    piece = "".join(text)
                print("".join(c if c.isprintable() or c in "\n\t" else repr(c)[1:-1]
                              for c in piece), end="", flush=True)
        raise ValueError("Stream ended early")
    finally:
        conn.close()


def main():
    info = request("models")
    model = info["id"]
    print(model, "•", info.get("weights"))
    print("History stays in this session. /new resets it. /quit exits.")
    messages = []
    while True:
        prompt = input("You > ")
        if prompt == "/quit":
            return
        if prompt == "/new":
            messages.clear()
            continue
        if not prompt.strip():
            continue
        turn = {"role": "user", "content": prompt}
        try:
            answer = request("chat/completions", dict(model=model, messages=messages+[turn], stream=True))
        except ValueError as exc:
            print(exc)
            continue
        messages.append(turn)
        if answer.strip():
            messages.append({"role": "assistant", "content": answer})
        else:
            print("[No visible model output.]")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print()
    except (OSError, http.client.HTTPException, ValueError) as exc:
        sys.exit(f"{exc} — start Serve.command, then retry.")
