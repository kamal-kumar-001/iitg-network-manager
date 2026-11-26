"""Bounded connectivity checks using the operating system and HTTPS."""

import socket
import subprocess
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from config import INTERNET_URLS, PORTAL_URL, TIMEOUT
from portal import LoginFormParser, fetch_login_page, is_portal_redirect, parse_login_form


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def default_route(timeout=2):
    try:
        result = subprocess.run(["ip", "-4", "route", "show", "default"], capture_output=True,
                                text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    for line in result.stdout.splitlines():
        parts = line.split()
        if "via" in parts and "dev" in parts:
            return parts[parts.index("via") + 1], parts[parts.index("dev") + 1]
    return None, None


def ethernet_up(interface, timeout=2):
    try:
        result = subprocess.run(["ip", "-brief", "link", "show", "dev", interface],
                                capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if not result.stdout.strip():
        return False
    return "UP" in result.stdout.splitlines()[0]


def any_ethernet_up(timeout=2):
    try:
        result = subprocess.run(["ip", "-brief", "link"], capture_output=True,
                                text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    candidates = [line.split() for line in result.stdout.splitlines()
                  if line.split() and not line.split()[0].startswith(("lo", "docker", "br-", "veth", "virbr", "tun", "tap"))]
    return any(len(parts) > 1 and parts[1] == "UP" for parts in candidates)


def gateway_reachable(gateway, timeout=2):
    try:
        result = subprocess.run(["ping", "-n", "-c", "1", "-W", str(timeout), gateway],
                                capture_output=True, timeout=timeout + 1, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.returncode == 0


def fetch_status(url, timeout=TIMEOUT):
    request = Request(url, headers={"User-Agent": "IITG-Network-Monitor/1.0", "Connection": "close"})
    try:
        with build_opener(NoRedirect).open(request, timeout=timeout) as response:
            return response.status, response.headers.get("Location"), response.read(8192)
    except HTTPError as error:
        return error.code, error.headers.get("Location"), b""


def probe(internet_urls=INTERNET_URLS, portal_url=PORTAL_URL):
    gateway, interface = default_route()
    if not interface:
        if any_ethernet_up() is False:
            return "no_ethernet", "No active network interface"
        return "no_gateway", "No default IPv4 route"
    up = ethernet_up(interface)
    if up is False:
        return "no_ethernet", f"{interface} is down"
    gateway_ok = gateway_reachable(gateway)

    dns_failed = False
    for url in internet_urls:
        try:
            socket.getaddrinfo(urlparse(url).hostname, 443, type=socket.SOCK_STREAM)
            status, location, body = fetch_status(url)
            if is_portal_redirect(location):
                return "portal_required", "External HTTPS request redirected to the campus portal"
            if status == 200:
                parser = LoginFormParser()
                parser.feed(body.decode("utf-8", errors="replace"))
                if parser.fields.get("magic") and parser.fields.get("4Tredir"):
                    return "portal_required", "External HTTPS request returned the campus login form"
            if status == 204 or (status == 200 and url != internet_urls[0]):
                return "connected", f"HTTPS check succeeded ({urlparse(url).hostname})"
        except (socket.gaierror, URLError) as error:
            reason = getattr(error, "reason", error)
            if isinstance(reason, socket.gaierror):
                dns_failed = True
            continue
        except (TimeoutError, OSError):
            continue

    if dns_failed:
        return "dns_failure", "One or more external DNS lookups failed"

    try:
        page_url, status, html = fetch_login_page(portal_url)
        parse_login_form(html, page_url)
        return "portal_reachable", "Login form is available; authentication state is not inferred from this page"
    except Exception:
        if gateway_ok is False:
            return "no_gateway", f"Default gateway {gateway} did not respond and portal access failed"
        return "external_service_unavailable", "External checks failed and the portal login page was not confirmed"
