"""Container-local transport for Codex. Journal only model, effort and usage."""
import ctypes
import http.client
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG_LOCK = threading.Lock()


def record(**event):
    with LOG_LOCK:
        with open("/run/response-usage.jsonl", "a") as log:
            print(json.dumps(dict(at=time.time(), **event)), file=log, flush=True)


def request_json(data, encoding):
    if encoding == "zstd":
        zstd = ctypes.CDLL("libzstd.so.1")
        zstd.ZSTD_decompressBound.restype = ctypes.c_ulonglong
        size = zstd.ZSTD_decompressBound(data, len(data))
        if size > 128 * 1024 * 1024:
            raise ValueError("Oversize request")
        buf = ctypes.create_string_buffer(size)
        written = zstd.ZSTD_decompress(buf, size, data, len(data))
        if written < 0:
            raise ValueError("Invalid zstd request")
        data = buf.raw[:written]
    return json.loads(data)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.split("?")[0] != "/models":
            self.send_error(404)
            return
        conn = http.client.HTTPSConnection("chatgpt.com", timeout=30)
        try:
            headers = {k: v for k, v in self.headers.items()
                       if k.lower() not in ("host", "connection", "accept-encoding")}
            conn.request("GET", "/backend-api/codex" + self.path, headers=headers)
            response = conn.getresponse()
            self.send_response(response.status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(response.read())
        finally:
            conn.close()

    def do_POST(self):
        if self.path != "/responses" or os.path.exists("/run/stop-requests"):
            self.send_error(403)
            return
        data = self.rfile.read(int(self.headers["Content-Length"]))
        request = request_json(data, self.headers.get("Content-Encoding"))
        ident = str(uuid.uuid4())
        effort = (request.get("reasoning") or {}).get("effort")
        record(request=ident, model=request.get("model"), effort=effort)
        conn = http.client.HTTPSConnection("chatgpt.com", timeout=180)
        try:
            headers = {k: v for k, v in self.headers.items()
                       if k.lower() not in ("host", "connection", "accept-encoding")}
            conn.request("POST", "/backend-api/codex/responses", data, headers)
            response = conn.getresponse()
            self.send_response(response.status)
            for k, v in response.getheaders():
                if k.lower() not in ("connection", "transfer-encoding", "content-length"):
                    self.send_header(k, v)
            self.end_headers()
            connected = True
            for line in response:
                if line.startswith(b"data: {"):
                    event = json.loads(line[6:])
                    r = event.get("response", {})
                    if r.get("usage"):
                        u = r["usage"]
                        record(completed=ident, kind=event["type"], model=r.get("model"),
                               response_id=r.get("id"), usage={k: u[k] for k in (
                                   "input_tokens", "output_tokens", "input_tokens_details",
                                   "output_tokens_details")})
                if connected:
                    try:
                        self.wfile.write(line)
                    except OSError:
                        connected = False
            record(closed=ident, status=response.status)
        except (OSError, http.client.HTTPException) as exc:
            record(closed=ident, transport_error=type(exc).__name__)
        finally:
            conn.close()


if __name__ == "__main__":
    os.umask(0o077)
    ThreadingHTTPServer(("127.0.0.1", 8741), Handler).serve_forever()
