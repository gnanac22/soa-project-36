import io
import json
import re

class MockSocket:
    def __init__(self, raw_input: bytes):
        self.rfile = io.BytesIO(raw_input)
        self.wfile = io.BytesIO()

    def makefile(self, mode, *args, **kwargs):
        if 'r' in mode:
            return self.rfile
        return self.wfile

    def sendall(self, b: bytes):
        self.wfile.write(b)

class DummyServer:
    def __init__(self, eureka_client=None):
        self.eureka_client = eureka_client

def dispatch_http(handler_cls, method: str, path: str, headers: dict = None, body: dict = None, server_obj=None):
    if headers is None:
        headers = {}
    if server_obj is None:
        server_obj = DummyServer()

    body_bytes = b""
    if body is not None:
        body_bytes = json.dumps(body).encode('utf-8')
        headers["Content-Length"] = str(len(body_bytes))
        headers["Content-Type"] = "application/json"

    # Construct raw HTTP request stream
    header_lines = [f"{k}: {v}" for k, v in headers.items()]
    headers_str = "\r\n".join(header_lines)
    raw_req = f"{method} {path} HTTP/1.1\r\nHost: localhost\r\n{headers_str}\r\n\r\n".encode('utf-8') + body_bytes

    sock = MockSocket(raw_req)
    try:
        handler_cls(sock, ('127.0.0.1', 0), server_obj)
    except Exception as e:
        import traceback
        traceback.print_exc()

    raw_resp = sock.wfile.getvalue()
    if not raw_resp:
        return 500, {"error": "Empty response from handler"}

    # Parse HTTP response line and headers
    header_part, _, body_part = raw_resp.partition(b"\r\n\r\n")
    header_lines = header_part.decode('utf-8', errors='ignore').split('\r\n')
    status_line = header_lines[0]
    match = re.match(r"HTTP/\d\.\d\s+(\d+)", status_line)
    status_code = int(match.group(1)) if match else 200

    parsed_body = {}
    if body_part:
        try:
            parsed_body = json.loads(body_part.decode('utf-8'))
        except Exception:
            parsed_body = {"raw": body_part.decode('utf-8', errors='ignore')}

    return status_code, parsed_body
