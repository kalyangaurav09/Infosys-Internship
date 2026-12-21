"""Vercel WSGI entry point for the existing BugFlow HTTP handler."""
from io import BytesIO
from threading import Lock
import traceback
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


def error_response(start_response, status, message):
    import json
    body = json.dumps({"error": message}).encode("utf-8")
    start_response(status, [("Content-Type", "application/json; charset=utf-8"),
                            ("Content-Length", str(len(body))), ("Cache-Control", "no-store")])
    return [body]


def log_failure(stage, exc):
    # Exception messages from database drivers can contain connection details.
    print(f"BugFlow {stage} failed: {type(exc).__name__}", flush=True)
    print("".join(traceback.format_tb(exc.__traceback__)), flush=True)


def app(environ, start_response):
    path = environ.get("PATH_INFO") or "/"
    static_request = environ.get("REQUEST_METHOD") == "GET" and path in (
        "/", "/index.html", "/app.js", "/styles.css", "/auth.css")
    if not static_request:
        if server.on_vercel() and not server.database_url():
            return error_response(start_response, "503 Service Unavailable",
                                  "Set DATABASE_URL or connect a PostgreSQL integration in Vercel, then redeploy.")
        try:
            ensure_initialized()
        except Exception as exc:
            log_failure("database initialization", exc)
            if isinstance(exc, RuntimeError) and str(exc).startswith("Production setup requires"):
                message = "Configure BUGFLOW_ADMIN_USERNAME, BUGFLOW_ADMIN_PASSWORD and BUGFLOW_ADMIN_NAME, then redeploy."
            else:
                message = "Database unavailable. Check DATABASE_URL and database access in Vercel."
            return error_response(start_response, "503 Service Unavailable", message)
    try:
        return serve_request(environ, start_response)
    except Exception as exc:
        log_failure("request", exc)
        return error_response(start_response, "500 Internal Server Error",
                              "The workspace could not complete this request. Check Vercel runtime logs.")


def serve_request(environ, start_response):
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
