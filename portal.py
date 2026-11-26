"""Safe, read-only helpers for inspecting the captive portal."""

from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


class LoginFormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.action = None
        self.fields = {}
        self._in_form = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form" and self.action is None:
            self._in_form = True
            self.action = attrs.get("action")
        elif tag == "input" and self._in_form and attrs.get("type", "").lower() == "hidden":
            name = attrs.get("name")
            if name:
                self.fields[name] = attrs.get("value", "")

    def handle_endtag(self, tag):
        if tag == "form":
            self._in_form = False


def validate_action(page_url, action):
    validate_portal_url(page_url)
    if not action:
        raise ValueError("portal form has no action")
    page = urlparse(page_url)
    destination = urlparse(urljoin(page_url, action))
    if (destination.scheme, destination.hostname, destination.port) != (
        "https", "agnigarh.iitg.ac.in", 1442
    ):
        raise ValueError("portal form action is outside the approved HTTPS origin")
    return destination.geturl()


def validate_portal_url(url):
    parsed = urlparse(url)
    if ((parsed.scheme, parsed.hostname, parsed.port) != ("https", "agnigarh.iitg.ac.in", 1442)
            or parsed.username is not None or parsed.password is not None):
        raise ValueError("unexpected portal URL")
    return parsed.geturl()


def parse_login_form(html, page_url):
    validate_portal_url(page_url)
    parser = LoginFormParser()
    parser.feed(html)
    if not parser.action or not parser.fields.get("magic") or not parser.fields.get("4Tredir"):
        raise ValueError("expected portal login form fields were not found")
    validate_portal_url(parser.fields["4Tredir"])
    return validate_action(page_url, parser.action), parser.fields


def fetch_login_page(url, timeout=8):
    request = Request(url, headers={"User-Agent": "IITG-Network-Monitor/1.0", "Connection": "close"})
    with urlopen(request, timeout=timeout) as response:
        html = response.read(65536).decode("utf-8", errors="replace")
        return response.geturl(), response.status, html


def is_portal_redirect(location):
    if not location:
        return False
    return urlparse(location).hostname == "agnigarh.iitg.ac.in"
