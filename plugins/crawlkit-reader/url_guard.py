"""Public-only, DNS-pinned HTTP fetch for untrusted article and feed URLs."""
import http.client
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

DEFAULT_UA = "CrawlKitReader/1.0 (+https://github.com/fatedawn/crawlkit)"
MAX_FETCH_BYTES = 2 * 1024 * 1024

def _validate_http_url(url: str):
    parsed = urlsplit((url or "").strip())
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username is not None or parsed.password is not None):
        raise ValueError("Only public http:// or https:// URLs without credentials are supported")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("Invalid URL port") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Invalid URL port")
    return parsed, port


def _public_address(host: str, port: int) -> str:
    addresses = {entry[4][0] for entry in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise ValueError("URL resolves to a non-public address")
    return sorted(addresses)[0]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self):
        self.sock = socket.create_connection((self.address, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self):
        sock = socket.create_connection((self.address, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def _http_get_text(url: str, timeout: float = 15.0) -> str:
    current = url
    for _ in range(6):
        parsed, port = _validate_http_url(current)
        address = _public_address(parsed.hostname, port)
        cls = _PinnedHTTPSConnection if parsed.scheme == "https" else _PinnedHTTPConnection
        conn = cls(parsed.hostname, port, address, timeout)
        try:
            path = (parsed.path or "/") + ("?" + parsed.query if parsed.query else "")
            conn.request("GET", path, headers={"Host": parsed.netloc, "User-Agent": DEFAULT_UA, "Accept": "*/*"})
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                location = resp.getheader("Location")
                if not location:
                    raise ValueError("Redirect without Location")
                current = urljoin(current, location)
                continue
            if resp.status >= 400:
                raise ValueError(f"HTTP {resp.status}")
            data = resp.read(MAX_FETCH_BYTES + 1)
            if len(data) > MAX_FETCH_BYTES:
                data = data[:MAX_FETCH_BYTES]
            charset = resp.headers.get_content_charset() or "utf-8"
            return data.decode(charset, errors="replace")
        finally:
            conn.close()
    raise ValueError("Too many redirects")

