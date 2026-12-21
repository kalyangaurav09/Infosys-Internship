import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
import wsgi
from database import Row


class WsgiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        cls.environment = patch.dict("os.environ", {"VERCEL": "", "DATABASE_URL": "", "BUGFLOW_ENV": "development"})
        cls.environment.start()
        cls.database = patch.object(server, "DB_PATH", Path(cls.directory.name) / "test.sqlite3")
        cls.database.start()
        wsgi._initialized = False

    @classmethod
    def tearDownClass(cls):
        wsgi._initialized = False
        cls.database.stop()
        cls.environment.stop()
        cls.directory.cleanup()

    def request(self, path, method="GET", payload=None, token=None):
        body = json.dumps(payload).encode() if payload is not None else b""
        env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": "",
               "wsgi.input": io.BytesIO(body), "CONTENT_LENGTH": str(len(body)),
               "CONTENT_TYPE": "application/json"}
        if token:
            env["HTTP_AUTHORIZATION"] = "Bearer " + token
        response = {}
        def start(status, headers):
            response.update(status=int(status.split()[0]), headers=dict(headers))
        response["body"] = b"".join(wsgi.app(env, start))
        return response

    def test_static_allowlist_and_headers(self):
        response = self.request("/")
        self.assertEqual(response["status"], 200)
        self.assertIn(b"BugFlow", response["body"])
        self.assertIn("Content-Security-Policy", response["headers"])
        for path in ("/server.py", "/.env", "/bugflow.sqlite3", "/.git/config"):
            self.assertEqual(self.request(path)["status"], 404)

    def test_login_and_authenticated_state(self):
        self.assertEqual(self.request("/api/state")["status"], 401)
        login = self.request("/api/login", "POST", {"username": "gaurav", "password": "admin123"})
        self.assertEqual(login["status"], 200)
        token = json.loads(login["body"])["token"]
        state = self.request("/api/state", token=token)
        self.assertEqual(state["status"], 200)
        self.assertEqual(json.loads(state["body"])["user"]["role"], "Admin")

    def test_postgres_row_compatibility(self):
        row = Row(zip(("name", "count"), ("example", 2)))
        self.assertEqual(row[0], "example")
        self.assertEqual(row["count"], 2)
        self.assertEqual(dict(row), {"name": "example", "count": 2})


if __name__ == "__main__":
    unittest.main()
