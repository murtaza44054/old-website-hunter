import socket
import unittest
from unittest.mock import Mock, patch

from hunter.audit import UnsafeWebsiteError, _fetch


PUBLIC_DNS_RESULT = [
    (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 443))
]
PRIVATE_DNS_RESULT = [
    (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("127.0.0.1", 443))
]


class SafeFetchTests(unittest.TestCase):
    @patch("hunter.audit.requests.get")
    @patch("hunter.audit.socket.getaddrinfo", return_value=PRIVATE_DNS_RESULT)
    def test_blocks_private_dns_before_making_http_request(self, getaddrinfo, http_get):
        with self.assertRaises(UnsafeWebsiteError):
            _fetch("https://example.test/")

        getaddrinfo.assert_called_once()
        http_get.assert_not_called()

    @patch("hunter.audit.requests.get")
    @patch("hunter.audit.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT)
    def test_blocks_redirect_to_private_ip(self, getaddrinfo, http_get):
        response = Mock(status_code=302, headers={"location": "http://127.0.0.1/"})
        http_get.return_value = response

        with self.assertRaises(UnsafeWebsiteError):
            _fetch("https://example.test/")

        response.close.assert_called_once()
        http_get.assert_called_once()

    @patch("hunter.audit.requests.get")
    @patch("hunter.audit.socket.getaddrinfo", return_value=PUBLIC_DNS_RESULT)
    def test_follows_redirect_after_validating_public_destination(self, getaddrinfo, http_get):
        redirect = Mock(status_code=302, headers={"location": "https://www.example.test/"})
        page = Mock(
            status_code=200,
            headers={"content-type": "text/html"},
            text="<html>public site</html>",
        )
        http_get.side_effect = [redirect, page]

        result = _fetch("https://example.test/")

        self.assertEqual(result, ("<html>public site</html>", "https://www.example.test/", 200))
        self.assertEqual(http_get.call_count, 2)
        self.assertEqual(getaddrinfo.call_count, 2)


if __name__ == "__main__":
    unittest.main()
