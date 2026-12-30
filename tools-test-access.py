#!/usr/bin/env python3
"""Exercise portal routes without FreeRDP, guacd, PAM or a real broker."""
import importlib.util
import http.client
import json
from pathlib import Path
import tempfile
import threading
import types
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("portal", Path(__file__).with_name("weston-rail-web.py"))
portal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portal)


class AccessTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        path = Path(self.temp.name) / "apps.conf"
        path.write_text("[app]\nname=allowed\ncommand=/bin/true\ngroup=office\n"
                        "[app]\nname=secret\ncommand=/bin/false\ngroup=admin\n")
        portal.CONFIG = types.SimpleNamespace(apps_conf=str(path), insecure_cookie=True, verbose=False,
                                              trusted_proxy=[])
        self.revoked = False
        self.requests = []

        def broker(request, extra=""):
            self.requests.append((request, extra))
            if request == "AUTHWEB eve":
                return "ERR too many attempts\n"
            if request == "AUTHWEB alice" and extra.split("\n")[0] == "correct" and not self.revoked:
                return "OK\n"
            if not self.revoked and request in ("WEBACCESS alice", "WEBAPP alice allowed"):
                return "OK\n"
            if not self.revoked and request == "WEBAPPS alice":
                return "OK\nallowed\n"
            return "ERR access refused\n"

        self.mock = patch.object(portal, "broker", broker)
        self.mock.start()
        self.server = portal.ThreadingHTTPServer(("127.0.0.1", 0), portal.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.cookie = ""

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.mock.stop()
        self.temp.cleanup()

    def request(self, method, path, data=None, headers=None):
        headers = dict(headers or {})
        if self.cookie:
            headers["Cookie"] = self.cookie
        if data is not None:
            data = json.dumps(data)
            headers["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        connection.request(method, path, data, headers)
        response = connection.getresponse()
        cookie = response.getheader("Set-Cookie")
        if cookie:
            self.cookie = cookie.split(";")[0]
        body = response.read()
        status = response.status
        connection.close()
        return status, body

    def test_denial_and_revocation(self):
        self.assertEqual(self.request("GET", "/api/apps")[0], 401)
        self.assertEqual(self.request("POST", "/api/login", {"user": "bob", "password": "correct"})[0], 401)
        self.assertEqual(self.request("POST", "/api/login", {"user": "alice", "password": "correct"})[0], 200)
        status, body = self.request("GET", "/api/apps")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["apps"], [{"name": "allowed", "title": "Allowed", "group": "office"}])
        self.assertEqual(self.request("GET", "/api/icon/secret")[0], 404)
        self.assertEqual(self.request("GET", "/ws?app=secret", headers={"Sec-WebSocket-Key": "abc"})[0], 404)
        self.revoked = True
        self.assertEqual(self.request("GET", "/api/apps")[0], 401)
        self.assertEqual(self.request("GET", "/api/icon/allowed")[0], 401)
        self.assertEqual(self.request("GET", "/ws?app=allowed", headers={"Sec-WebSocket-Key": "abc"})[0], 401)

    def test_newline_rejected_before_broker(self):
        self.assertEqual(portal.broker_auth("alice\nCONNECT bob", "correct"), "refused")
        self.assertEqual(portal.broker_auth("alice", "correct\n"), "refused")
        self.assertEqual(self.requests, [])

    def test_throttled(self):
        status, body = self.request("POST", "/api/login", {"user": "eve", "password": "x"},
                                    {"X-Forwarded-For": "1.2.3.4, 192.0.2.7"})
        self.assertEqual(status, 429)
        self.assertIn("Fehlversuche", json.loads(body)["error"])
        self.assertEqual(self.requests, [("AUTHWEB eve", "x\nrhost=192.0.2.7\n")])

    def test_client_address(self):
        import ipaddress
        proxy = [ipaddress.ip_network("10.0.0.0/24")]
        address = portal.client_address
        self.assertEqual(address("192.0.2.1", "9.9.9.9", proxy), "192.0.2.1")     # erfunden
        self.assertEqual(address("127.0.0.1", "9.9.9.9, 192.0.2.7", []), "192.0.2.7")
        self.assertEqual(address("127.0.0.1", "192.0.2.7, 10.0.0.5", proxy), "192.0.2.7")
        self.assertEqual(address("127.0.0.1", "", []), "")
        self.assertEqual(address("127.0.0.1", "x\nrhost=1.1.1.1", []), "")
        self.assertEqual(address("::ffff:192.0.2.1", "", []), "192.0.2.1")


if __name__ == "__main__":
    unittest.main()
