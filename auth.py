"""One-shot portal form authentication, using systemd-provided credentials."""

import http.cookiejar
import html
import logging
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

from config import INTERNET_URLS, PORTAL_URL, TIMEOUT, env_file_path, read_env_file
from connectivity import fetch_status
from portal import parse_login_form, validate_portal_url


class RedirectRecorder(HTTPRedirectHandler):
    def __init__(self):
        super().__init__()
        self.urls = []

    def redirect_request(self, request, fp, code, message, headers, new_url):
        self.urls.append(new_url)
        return super().redirect_request(request, fp, code, message, headers, new_url)


def find_keepalive_url(final_url, redirects, body):
    text = html.unescape(body.decode("utf-8", errors="replace"))
    body_candidates = re.findall(
        r"(?:https://agnigarh\.iitg\.ac\.in:1442)?/?keepalive\?[^\s\"'<>]+", text
    )
    candidates = [*body_candidates, *redirects, final_url]
    for candidate in reversed(candidates):
        try:
            return validate_keepalive_url(candidate if candidate.startswith("https://")
                                          else "https://agnigarh.iitg.ac.in:1442/" + candidate.lstrip("/"))
        except ValueError:
            continue
    raise ValueError("portal response did not contain a keepalive URL")


def load_systemd_credentials(directory=None):
    directory = directory or os.environ.get("CREDENTIALS_DIRECTORY")
    source = Path(directory) / "portal-env" if directory else env_file_path()
    values = read_env_file(source)
    username = values.get("PORTAL_USERNAME", "")
    password = values.get("PORTAL_PASSWORD", "")
    if not username or not password:
        raise ValueError("portal credentials are missing from the protected env file")
    return username, password


def validate_keepalive_url(url):
    parsed = urlparse(url)
    if ((parsed.scheme, parsed.hostname, parsed.port, parsed.path) !=
            ("https", "agnigarh.iitg.ac.in", 1442, "/keepalive")
            or parsed.username is not None or parsed.password is not None
            or not parsed.query or parsed.fragment):
        raise ValueError("portal did not provide a valid keepalive URL")
    return parsed.geturl()


class PortalSession:
    def __init__(self, username, password, timeout=TIMEOUT):
        if not username or not password:
            raise ValueError("portal credentials are empty")
        self.username = username
        self.password = password
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.redirect_recorder = RedirectRecorder()
        self.opener = build_opener(self.redirect_recorder, HTTPCookieProcessor(self.jar))
        self.keepalive_url = None

    def _internet_ok(self):
        for url in INTERNET_URLS:
            status, _, _ = fetch_status(url, timeout=self.timeout)
            if status == 204 or (url == INTERNET_URLS[1] and status == 200):
                return True
        return False

    def login(self):
        """Submit a fresh portal form and capture its dynamic keepalive URL."""
        request = Request(PORTAL_URL, headers={"User-Agent": "IITG-Network-Monitor/1.0", "Connection": "close"})
        with self.opener.open(request, timeout=self.timeout) as response:
            page_url = validate_portal_url(response.geturl())
            html = response.read(65536).decode("utf-8", errors="replace")
        self.redirect_recorder.urls.clear()
        action, fields = parse_login_form(html, page_url)
        fields.update(username=self.username, password=self.password)
        post = Request(action, data=urlencode(fields).encode(),
                       headers={"User-Agent": "IITG-Network-Monitor/1.0", "Content-Type": "application/x-www-form-urlencoded"},
                       method="POST")
        with self.opener.open(post, timeout=self.timeout) as response:
            body = response.read(65536)
            final_url = response.geturl()
            try:
                self.keepalive_url = find_keepalive_url(final_url, self.redirect_recorder.urls, body)
            except ValueError:
                logging.warning("portal login response lacked a keepalive target (path=%s, redirects=%s, body_marker=%s)",
                                urlparse(final_url).path, len(self.redirect_recorder.urls),
                                b"keepalive" in body.lower())
                raise
        return self._internet_ok()

    def _keepalive(self):
        request = Request(self.keepalive_url,
                          headers={"User-Agent": "IITG-Network-Monitor/1.0", "Connection": "close"})
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                final_url = urlparse(response.geturl())
                if (final_url.scheme, final_url.hostname, final_url.port) == (
                    "https", "agnigarh.iitg.ac.in", 1442
                ) and final_url.path != "/keepalive":
                    self.keepalive_url = None
                    return False
                self.keepalive_url = validate_keepalive_url(response.geturl())
                if not 200 <= response.status < 400:
                    return False
                response.read(2048)
        except HTTPError as error:
            # An explicit HTTP rejection means the token expired; network errors are retried later.
            if error.code in (401, 403, 404):
                self.keepalive_url = None
                return False
            return None
        except (URLError, TimeoutError, OSError):
            return None
        return True if self._internet_ok() else None

    def refresh(self):
        """GET the dynamic keepalive URL; re-login only if the session is rejected."""
        if self.keepalive_url:
            result = self._keepalive()
            if result is not False:
                return result is True
        return self.login()


def authenticate(username, password, timeout=TIMEOUT):
    """One-shot login; the monitor keeps the session object for periodic keepalives."""
    return PortalSession(username, password, timeout).login()


def portal_session_from_systemd(directory=None):
    return PortalSession(*load_systemd_credentials(directory))


def authenticate_from_systemd(directory=None):
    return portal_session_from_systemd(directory).login()
