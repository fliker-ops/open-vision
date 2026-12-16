"""Network diagnostics."""

from __future__ import annotations

import platform
import socket
import ssl
import subprocess
import time
import urllib.parse
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import httpx

from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from openvision.context import ToolContext

_HOST_OK = set("abcdefghijklmnopqrstuvwxyz0123456789.-:")


def _check_host(host: str) -> str:
    host = host.strip().lower()
    if not host or not set(host) <= _HOST_OK or host.startswith("-"):
        raise ToolError("Invalid host name")
    return host


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def check_website(ctx: ToolContext, url: str) -> str:
        """Check whether a website is up: status code, response time, final URL.

        Args:
            url: http(s) URL.
        """
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        start = time.perf_counter()
        try:
            r = httpx.get(url, timeout=15, follow_redirects=True)
        except httpx.HTTPError as exc:
            return f"DOWN: {exc}"
        ms = (time.perf_counter() - start) * 1000
        return f"{'UP' if r.status_code < 500 else 'ERROR'} {r.status_code} in {ms:.0f} ms" \
               f" → {r.url}"

    @reg.tool()
    def ping_host(ctx: ToolContext, host: str, count: int = 4) -> str:
        """Ping a host to test connectivity and latency.

        Args:
            host: Host name or IP.
            count: Number of pings (1-10).
        """
        host = _check_host(host)
        flag = "-n" if platform.system() == "Windows" else "-c"
        try:
            proc = subprocess.run(["ping", flag, str(max(1, min(count, 10))), host],
                                  capture_output=True, text=True, timeout=30)
        except FileNotFoundError as exc:
            raise ToolError("ping is not available") from exc
        return (proc.stdout or proc.stderr)[-2000:]

    @reg.tool()
    def dns_lookup(ctx: ToolContext, host: str) -> str:
        """Resolve a host name to its IP addresses.

        Args:
            host: Domain, e.g. "github.com".
        """
        try:
            infos = socket.getaddrinfo(_check_host(host), None)
        except socket.gaierror as exc:
            raise ToolError(f"Lookup failed: {exc}") from exc
        return "\n".join(sorted({i[4][0] for i in infos}))

    @reg.tool()
    def local_ip(ctx: ToolContext) -> str:
        """This computer's local network IP address and host name."""
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        except OSError:
            ip = "127.0.0.1"
        finally:
            s.close()
        return f"{ip} ({socket.gethostname()})"

    @reg.tool()
    def public_ip(ctx: ToolContext) -> str:
        """This connection's public IP address (asks api.ipify.org)."""
        try:
            return httpx.get("https://api.ipify.org", timeout=10).text.strip()
        except httpx.HTTPError as exc:
            raise ToolError(str(exc)) from exc

    @reg.tool()
    def port_check(ctx: ToolContext, host: str, port: int) -> str:
        """Check whether a TCP port is open (e.g. is my local server running?).

        Args:
            host: Host name or IP.
            port: TCP port.
        """
        try:
            with socket.create_connection((_check_host(host), port), timeout=3):
                return f"{host}:{port} is open"
        except OSError:
            return f"{host}:{port} is closed or unreachable"

    @reg.tool()
    def parse_url(ctx: ToolContext, url: str) -> str:
        """Split a URL into scheme, host, path and query parameters.

        Args:
            url: The URL.
        """
        u = urllib.parse.urlparse(url)
        params = urllib.parse.parse_qs(u.query)
        return (f"scheme: {u.scheme}\nhost: {u.hostname}\nport: {u.port}\npath: {u.path}\n"
                f"params: {params}\nfragment: {u.fragment}")

    @reg.tool(risk=Risk.CONFIRM)
    def download_file(ctx: ToolContext, url: str, filename: str = "") -> str:
        """Download a file into the workspace (asks first, 200 MB limit).

        Args:
            url: http(s) URL.
            filename: Name to save as (defaults to the URL's file name).
        """
        if not url.startswith(("http://", "https://")):
            raise ToolError("Only http(s) URLs")
        name = filename or urllib.parse.urlparse(url).path.rsplit("/", 1)[-1] or "download"
        target = resolve_in_workspace(ctx, f"downloads/{name}")
        if not ctx.permissions.request("Download file", f"{url}\n→ {target}", Risk.CONFIRM):
            raise ToolError("User declined.")
        target.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        with httpx.stream("GET", url, timeout=60, follow_redirects=True) as r:
            r.raise_for_status()
            with target.open("wb") as fh:
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > 200_000_000:
                        raise ToolError("File larger than 200 MB")
                    fh.write(chunk)
        return f"Saved {target} ({size / 1e6:.1f} MB)"

    @reg.tool()
    def ssl_certificate(ctx: ToolContext, host: str) -> str:
        """Check a website's TLS certificate issuer and expiry date.

        Args:
            host: Domain, e.g. "example.com".
        """
        host = _check_host(host.removeprefix("https://").split("/")[0])
        context = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=10) as sock, \
                context.wrap_socket(sock, server_hostname=host) as tls:
            cert = tls.getpeercert()
        expires = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
        days = (expires - datetime.now(UTC)).days
        issuer = dict(x[0] for x in cert["issuer"]).get("organizationName", "?")
        return f"issuer: {issuer}\nexpires: {expires:%Y-%m-%d} ({days} days left)"

    @reg.tool()
    def http_headers(ctx: ToolContext, url: str) -> str:
        """Fetch the HTTP response headers of a URL.

        Args:
            url: http(s) URL.
        """
        try:
            r = httpx.head(url, timeout=15, follow_redirects=True)
        except httpx.HTTPError as exc:
            raise ToolError(str(exc)) from exc
        return f"{r.status_code}\n" + "\n".join(f"{k}: {v}" for k, v in r.headers.items())
