"""Local, single-request-at-a-time subset of the Chat Completions API."""
import argparse
import codecs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Lock
import time
from uuid import uuid4

from chat_input import encode, MAX_TOKENS

PORT = 8080


def request_args(data, model):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    allowed = {"model", "messages", "stream", "stream_options", "max_tokens",
               "max_completion_tokens", "temperature", "seed", "n"}
    extra = set(data) - allowed
    if extra:
        raise ValueError("Unsupported options: " + ", ".join(sorted(extra)))
    if data.get("model") != model.id:
        raise ValueError(f"Use model {model.id}")
    if data.get("n", 1) != 1:
        raise ValueError("Only one choice is supported")
    stream = data.get("stream", False)
    opts = data.get("stream_options") or {}
    if type(stream) is not bool or not isinstance(opts, dict) or set(opts) - {"include_usage"}:
        raise ValueError("Invalid streaming options")
    if type(opts.get("include_usage", False)) is not bool or (opts and not stream):
        raise ValueError("include_usage requires streaming and a boolean")
    pieces, spans = getattr(model, "encode", encode)(data.get("messages"))
    if "max_tokens" in data and "max_completion_tokens" in data:
        raise ValueError("Specify only one output token limit")
    limit = data.get("max_completion_tokens", data.get("max_tokens", min(160, MAX_TOKENS-len(pieces))))
    if type(limit) is not int or not 1 <= limit <= MAX_TOKENS-len(pieces):
        raise ValueError(f"Use 1 to {MAX_TOKENS-len(pieces)} output tokens for this conversation")
    temp = data.get("temperature", 0)
    seed = data.get("seed")
    if type(temp) not in (int, float) or not 0 <= temp <= 2:
        raise ValueError("Use temperature from 0 to 2")
    if seed is not None and (type(seed) is not int or seed < 0):
        raise ValueError("Use a nonnegative integer seed")
    return (pieces, spans, limit, temp, seed), stream, opts.get("include_usage", False)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def error(self, status, message):
        self.reply(status, {"error": {"message": message, "type": "invalid_request_error",
                                      "param": None, "code": None}})

    def local(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if host not in hosts or origin not in (None, f"http://{host}"):
            self.error(403, "Only local clients and the same browser origin are allowed.")
            return False
        return True

    def do_GET(self):
        if not self.local():
            return
        path = self.path.partition("?")[0]
        if path in ("/", "/v1", "/v1/"):
            nonce = uuid4().hex
            page = Path(__file__).with_name("chat.html").read_text()
            body = page.replace("{{nonce}}", nonce).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy",
                             f"default-src 'none'; script-src 'nonce-{nonce}'; "
                             f"style-src 'nonce-{nonce}'; connect-src 'self'; "
                             "img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)
            return
        if path != "/v1/models":
            return self.error(404, "Unknown endpoint")
        self.reply(200, dict(object="list", data=[dict(id=self.server.model.id, object="model",
                                                      created=self.server.created, owned_by="local",
                                                      weights=getattr(self.server.model, "version", "legacy"))]))

    def do_POST(self):
        if not self.local():
            return
        if self.path != "/v1/chat/completions":
            return self.error(404, "Unknown endpoint")
        if self.headers.get_content_type() != "application/json":
            return self.error(415, "Send application/json")
        model = self.server.model
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= getattr(self, "max_body", 1024*1024):
                return self.error(413, f"Require a JSON body up to {getattr(self, 'max_body', 1024*1024)//1048576} MiB")
            data = json.loads(self.rfile.read(length).decode("utf8"))
            args, stream, usage_chunk = request_args(data, model)
        except (ValueError, RecursionError) as e:
            return self.error(400, str(e))
        meta = dict(id="chatcmpl-"+uuid4().hex, created=int(time.time()), model=model.id)
        try:
            # Browsers may preconnect on idle sockets. Serve those independently
            # while serializing all inference on this single shared GPU model.
            with self.server.inference:
                generated = model.generate(*args)
                self.completion(meta, generated, len(args[0]), args[2], stream, usage_chunk)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return

    def completion(self, meta, generated, prompt_count, limit, stream, usage_chunk):
        def send(delta, finish=None, usage=None):
            choices = [] if usage else [dict(index=0, delta=delta, finish_reason=finish)]
            chunk = dict(meta, object="chat.completion.chunk", choices=choices)
            if usage_chunk:
                chunk["usage"] = usage
            self.wfile.write(("data: "+json.dumps(chunk)+"\n\n").encode())

        if stream:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            send(dict(role="assistant", content=""))
        output = []
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        count = 0
        for token in generated:
            count += 1
            piece = decoder.decode(self.server.model.token_bytes(token))
            output.append(piece)
            if stream and piece:
                send(dict(content=piece))
        tail = decoder.decode(b"", final=True)
        output.append(tail)
        if stream and tail:
            send(dict(content=tail))
        reason = "length" if count == limit else "stop"
        usage = dict(prompt_tokens=prompt_count, completion_tokens=count,
                     total_tokens=prompt_count+count)
        if stream:
            send({}, reason)
            if usage_chunk:
                send({}, usage=usage)
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            message = dict(role="assistant", content="".join(output))
            choice = dict(index=0, message=message, finish_reason=reason)
            self.reply(200, dict(meta, object="chat.completion", choices=[choice], usage=usage))


def server(port, size):
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.inference = Lock()
    try:
        if size == "transfer":
            from transferred_chat import TransferredChat
            http.model = TransferredChat()
        else:
            from chat_model import ChatModel
            http.model = ChatModel(size)
        http.created = int(time.time())
        return http
    except BaseException:
        http.server_close()
        raise


if __name__ == "__main__":
    from direct import SHAPES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--size", choices=[*SHAPES, "transfer"], default="transfer")
    opts = parser.parse_args()
    with server(opts.port, opts.size) as http:
        print(f"http://127.0.0.1:{http.server_port}/v1   {http.model.id}", flush=True)
        print(http.model.version, "on Metal", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
