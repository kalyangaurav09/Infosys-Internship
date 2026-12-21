"""Vercel WSGI entry point for the existing BugFlow HTTP handler."""
from io import BytesIO
from threading import Lock
from urllib.parse import quote

import server

_initialized = False
_init_lock = Lock()


class Buffer(BytesIO):
    def close(self):
        pass


class RequestStream:
    def __init__(self, request):
        self.input = BytesIO(request)
        self.output = Buffer()

    def makefile(self, mode, *args):
        return self.input if "r" in mode else self.output

    def sendall(self, data):
        self.output.write(data)


def ensure_initialized():
    global _initialized
    with _init_lock:
        if not _initialized:
            server.initialize()
            _initialized = True


def app(environ, start_response):
    ensure_initialized()
    try:
        length = int(environ.get("CONTENT_LENGTH") or "0")
    except ValueError:
        length = -1
    if length < 0 or length > server.MAX_BODY:
        start_response("413 Payload Too Large", [("Content-Type", "application/json")])
        return [b'{"error":"Request body is too large."}']
    path = quote(environ.get("PATH_INFO") or "/", safe="/")
    query = environ.get("QUERY_STRING", "")
    if query:
        path += "?" + query
    headers = []
    for key, value in environ.items():
        if key.startswith("HTTP_"):
            headers.append((key[5:].replace("_", "-"), value))
    for key in ("CONTENT_TYPE", "CONTENT_LENGTH"):
        if environ.get(key):
            headers.append((key.replace("_", "-"), environ[key]))
    request = (environ["REQUEST_METHOD"] + " " + path + " HTTP/1.0\r\n" +
               "".join(name + ": " + value + "\r\n" for name, value in headers) +
               "\r\n").encode("latin-1") + environ["wsgi.input"].read(length)
    stream = RequestStream(request)
    server.Handler(stream, (environ.get("REMOTE_ADDR", "127.0.0.1"), 0), None)
    head, body = stream.output.getvalue().split(b"\r\n\r\n", 1)
    lines = head.decode("latin-1").split("\r\n")
    status = lines[0].split(" ", 1)[1]
    response_headers = [tuple(line.split(": ", 1)) for line in lines[1:]]
    start_response(status, response_headers)
    return [body]
