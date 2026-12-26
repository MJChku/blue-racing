import http.client
import json
import threading
import unittest

import numpy as np
import mlx.core as mx

from chat_model import encode
from serve import server
from tokenizer import tokenize


def message(content, role="user"):
    return dict(role=role, content=content)


class ChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = server(0, "small")
        cls.model = cls.http.model
        cls.worker = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.worker.join()
        cls.http.server_close()

    def post(self, messages, status=200, **kwargs):
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_port, timeout=30)
        try:
            body = dict(model=self.model.id, messages=messages, **kwargs)
            conn.request("POST", "/v1/chat/completions", json.dumps(body),
                         {"Content-Type": "application/json"})
            resp = conn.getresponse()
            data = resp.read()
            self.assertEqual(resp.status, status, data)
            if status == 200 and kwargs.get("stream"):
                self.assertEqual(resp.getheader("Content-Type"), "text/event-stream")
                events = data.strip().split(b"\n\n")
                self.assertEqual(events.pop(), b"data: [DONE]")
                return [json.loads(event[6:]) for event in events]
            return json.loads(data)
        finally:
            conn.close()

    def test_browser_chat(self):
        port = self.http.server_port
        origin = f"http://127.0.0.1:{port}"
        for route in ("/", "/v1", "/v1/"):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("GET", route)
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Content-Type"), "text/html; charset=utf-8")
            self.assertIn(b"/v1/chat/completions", response.read())
            conn.close()
        body = json.dumps(dict(model=self.model.id, messages=[message("hi")], max_tokens=1))
        for site, expected in ((origin, 200), ("null", 403), ("https://example.org", 403)):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/v1/chat/completions", body,
                         {"Content-Type": "application/json", "Origin": site})
            response = conn.getresponse()
            self.assertEqual(response.status, expected, response.read())
            conn.close()

    def test_kv_cache(self):
        parts = list("A new signal ⚡ zx89".encode())
        cache = {}
        self.model.step(parts[:-2], cache)
        self.model.step(parts[-2:-1], cache)
        result = self.model.step(parts[-1:], cache)
        full = self.model.step(parts, {})
        self.assertEqual(len(cache), self.model.loops * self.model.stack.cfg.layers)
        self.assertLess(mx.max(mx.abs(result-full[-1:])).item(), 0.01)

    def test_multiturn_stream_and_isolation(self):
        first = [message("serial tag = 鉛筆77")]
        first_answer = self.post(first, max_tokens=2)["choices"][0]["message"]
        follow = [message("serial tag =")]
        alone = self.post(follow, max_completion_tokens=6)
        history = [*first, first_answer, *follow]
        answer = self.post(history, max_tokens=6)
        self.assertIn("content", answer["choices"][0]["message"])
        self.assertEqual(answer["usage"]["prompt_tokens"], len(encode(history)[0]))
        chunks = self.post(history, stream=True, stream_options={"include_usage": True}, max_tokens=6)
        self.assertEqual(chunks[-1]["usage"], answer["usage"])
        self.assertEqual(chunks[-2]["choices"][0]["finish_reason"], answer["choices"][0]["finish_reason"])
        self.assertEqual(len({chunk["id"] for chunk in chunks}), 1)
        output = "".join(chunk["choices"][0]["delta"].get("content","") for chunk in chunks[:-1])
        self.assertEqual(output, answer["choices"][0]["message"]["content"])
        self.assertEqual(alone["choices"], self.post(follow, max_tokens=6)["choices"])

    def test_rejection(self):
        for extra in (dict(tools=[{}]), dict(max_tokens=2048), dict(temperature=-1),
                      dict(stream="yes"), dict(max_tokens=0)):
            self.assertIn("error", self.post([message("hi")], status=400, **extra))
        for data in ([], [message("hi", "tool")], [message([dict(type="image_url")])],
                     [message("?"*2050)]):
            self.assertIn("error", self.post(data, status=400))

    def test_seed_and_roles(self):
        messages = [message("instructions", "system"), message("prior", "user"),
                    message("", "assistant"), message([dict(type="text", text="🌿")])]
        args = dict(seed=91, temperature=0.8, max_tokens=3)
        a = self.post(messages, **args)
        self.assertEqual(a["choices"], self.post(messages, **args)["choices"])
        self.assertLessEqual(a["usage"]["completion_tokens"], 3)
