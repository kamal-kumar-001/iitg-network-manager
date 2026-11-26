import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from auth import (PortalSession, authenticate, find_keepalive_url,
                  load_systemd_credentials, validate_keepalive_url)


HTML = ('<form action="/"><input type="hidden" name="magic" value="fresh">'
        '<input type="hidden" name="4Tredir" value="https://agnigarh.iitg.ac.in:1442/login?"></form>')


class Response:
    status = 200
    def __init__(self, body=b"", url="https://agnigarh.iitg.ac.in:1442/login?"):
        self.body, self.url = body, url
    def __enter__(self): return self
    def __exit__(self, *_): return None
    def geturl(self): return self.url
    def read(self, *_): return self.body


class Opener:
    def __init__(self): self.requests = []
    def open(self, request, timeout=None):
        self.requests.append(request)
        if len(self.requests) == 1:
            return Response(HTML.encode())
        return Response(b"ok", "https://agnigarh.iitg.ac.in:1442/keepalive?sessiontoken")


class AuthTests(unittest.TestCase):
    def test_reads_only_named_systemd_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "portal-env").write_text("PORTAL_USERNAME=user\nPORTAL_PASSWORD=secret\n")
            self.assertEqual(load_systemd_credentials(directory), ("user", "secret"))

    @patch("auth.fetch_status", return_value=(204, None, b""))
    @patch("auth.build_opener")
    def test_submits_fresh_form_and_requires_204(self, build_opener, _check):
        opener = Opener()
        build_opener.return_value = opener
        self.assertTrue(authenticate("user", "secret"))
        request = opener.requests[1]
        self.assertEqual(request.get_method(), "POST")
        self.assertIn(b"magic=fresh", request.data)
        self.assertIn(b"username=user", request.data)
        self.assertIn(b"password=secret", request.data)

    def test_keepalive_url_is_origin_and_path_checked(self):
        self.assertEqual(validate_keepalive_url(
            "https://agnigarh.iitg.ac.in:1442/keepalive?dynamic-token"),
            "https://agnigarh.iitg.ac.in:1442/keepalive?dynamic-token")
        with self.assertRaises(ValueError):
            validate_keepalive_url("https://example.com/keepalive?token")

    def test_finds_keepalive_in_redirect_or_response_body(self):
        url = find_keepalive_url("https://agnigarh.iitg.ac.in:1442/",
                                 ["https://agnigarh.iitg.ac.in:1442/keepalive?redirect-token"], b"")
        self.assertEqual(url, "https://agnigarh.iitg.ac.in:1442/keepalive?redirect-token")
        url = find_keepalive_url("https://agnigarh.iitg.ac.in:1442/",
                                 [], b'<a href="/keepalive?body-token">continue</a>')
        self.assertEqual(url, "https://agnigarh.iitg.ac.in:1442/keepalive?body-token")

    @patch("auth.fetch_status", return_value=(204, None, b""))
    @patch("auth.build_opener")
    def test_periodic_refresh_gets_dynamic_keepalive_url(self, build_opener, _check):
        opener = Opener()
        build_opener.return_value = opener
        session = PortalSession("user", "secret")
        self.assertTrue(session.login())
        self.assertTrue(session.refresh())
        self.assertEqual([request.get_method() for request in opener.requests], ["GET", "POST", "GET"])
        self.assertEqual(opener.requests[2].full_url, session.keepalive_url)


if __name__ == "__main__":
    unittest.main()
