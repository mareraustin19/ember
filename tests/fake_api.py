#!/usr/bin/env python3
"""A stand-in for the Claude API, so tests need no account and no internet.

A message that is JSON, {"name": ..., "input": ...}, makes the "model" call that
tool. It then answers with whatever the tool returned, so a test sees exactly
what the model would have seen. Anything else gets a short scripted answer.

    python3 tests/fake_api.py      # listens on 127.0.0.1:8898
"""
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def reply(messages):
    """The content block the "model" starts, and its one delta."""
    last = [m for m in messages if m["role"] == "user"][-1]["content"]
    if isinstance(last, str):
        last = [{"type": "text", "text": last}]
    results = [c for c in last if c["type"] == "tool_result"]
    calls = [c["text"] for c in last if c["type"] == "text" and c["text"].startswith("{")]
    if calls and not results:
        call = json.loads(calls[-1])
        block = {"type": "tool_use", "id": f"toolu_{time.time_ns()}", "name": call["name"], "input": {}}
        return block, {"type": "input_json_delta", "partial_json": json.dumps(call["input"])}
    text = json.dumps(results[-1].get("content")) if results else "This is a **test** answer."
    return {"type": "text", "text": ""}, {"type": "text_delta", "text": text}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        block, delta = reply(body["messages"])
        usage = {"input_tokens": 1, "output_tokens": 1}
        message = {"id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant", "model": body["model"],
                   "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage}
        stop = "tool_use" if block["type"] == "tool_use" else "end_turn"
        events = [
            {"type": "message_start", "message": message},
            {"type": "content_block_start", "index": 0, "content_block": block},
            {"type": "content_block_delta", "index": 0, "delta": delta},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": usage},
            {"type": "message_stop"},
        ]
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        for e in events:
            self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())
        self.close_connection = True


ThreadingHTTPServer(("127.0.0.1", 8898), Handler).serve_forever()
