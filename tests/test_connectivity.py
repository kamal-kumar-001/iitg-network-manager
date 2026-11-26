import unittest
import socket
from unittest.mock import patch

from connectivity import probe


class ConnectivityTests(unittest.TestCase):
    @patch("connectivity.default_route", return_value=(None, None))
    def test_no_default_route(self, _route):
        self.assertEqual(probe()[0], "no_gateway")

    @patch("connectivity.default_route", return_value=("192.0.2.1", "eth0"))
    @patch("connectivity.ethernet_up", return_value=False)
    def test_ethernet_down(self, _up, _route):
        self.assertEqual(probe()[0], "no_ethernet")

    @patch("connectivity.socket.getaddrinfo", return_value=[("", "", "", "", ("192.0.2.2", 443))])
    @patch("connectivity.fetch_status", return_value=(204, None, b""))
    @patch("connectivity.gateway_reachable", return_value=True)
    @patch("connectivity.ethernet_up", return_value=True)
    @patch("connectivity.default_route", return_value=("192.0.2.1", "eth0"))
    def test_204_means_connected(self, *_mocks):
        self.assertEqual(probe(internet_urls=("https://example.test/generate_204",))[0], "connected")

    @patch("connectivity.socket.getaddrinfo", return_value=[("", "", "", "", ("192.0.2.2", 443))])
    @patch("connectivity.fetch_status", return_value=(204, None, b""))
    @patch("connectivity.gateway_reachable", return_value=False)
    @patch("connectivity.ethernet_up", return_value=True)
    @patch("connectivity.default_route", return_value=("192.0.2.1", "eth0"))
    def test_icmp_block_does_not_override_https_success(self, *_mocks):
        self.assertEqual(probe(internet_urls=("https://example.test/generate_204",))[0], "connected")

    @patch("connectivity.socket.getaddrinfo", return_value=[("", "", "", "", ("192.0.2.2", 443))])
    @patch("connectivity.fetch_status", return_value=(200, None, b'<form><input type="hidden" name="magic" value="x"><input type="hidden" name="4Tredir" value="x"></form>'))
    @patch("connectivity.gateway_reachable", return_value=True)
    @patch("connectivity.ethernet_up", return_value=True)
    @patch("connectivity.default_route", return_value=("192.0.2.1", "eth0"))
    def test_login_form_on_external_check_means_portal_required(self, *_mocks):
        state, _ = probe(internet_urls=("https://example.test/generate_204",))
        self.assertEqual(state, "portal_required")

    @patch("connectivity.socket.getaddrinfo", side_effect=socket.gaierror(-2, "not found"))
    @patch("connectivity.gateway_reachable", return_value=True)
    @patch("connectivity.ethernet_up", return_value=True)
    @patch("connectivity.default_route", return_value=("192.0.2.1", "eth0"))
    def test_dns_failure_is_distinct(self, *_mocks):
        self.assertEqual(probe(internet_urls=("https://one.test/", "https://two.test/"))[0], "dns_failure")

    @patch("connectivity.fetch_login_page", side_effect=TimeoutError)
    @patch("connectivity.fetch_status", return_value=(503, None, b""))
    @patch("connectivity.socket.getaddrinfo", return_value=[("", "", "", "", ("192.0.2.2", 443))])
    @patch("connectivity.gateway_reachable", return_value=True)
    @patch("connectivity.ethernet_up", return_value=True)
    @patch("connectivity.default_route", return_value=("192.0.2.1", "eth0"))
    def test_external_failure_is_distinct_from_dns(self, *_mocks):
        self.assertEqual(probe(internet_urls=("https://one.test/", "https://two.test/"))[0],
                         "external_service_unavailable")


if __name__ == "__main__":
    unittest.main()
