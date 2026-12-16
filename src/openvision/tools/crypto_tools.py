"""Encoding, hashing and secrets tools."""

from __future__ import annotations

import base64
import hashlib
import html
import json
import math
import secrets
import string
import urllib.parse
import uuid
from typing import TYPE_CHECKING, Literal

from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from openvision.context import ToolContext

HashAlgo = Literal["md5", "sha1", "sha256", "sha512", "blake2b"]


def password_entropy(pw: str) -> float:
    pool = sum(n for cond, n in [
        (any(c.islower() for c in pw), 26), (any(c.isupper() for c in pw), 26),
        (any(c.isdigit() for c in pw), 10), (any(not c.isalnum() for c in pw), 32)] if cond)
    return len(pw) * math.log2(pool) if pool else 0.0


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def base64_encode(ctx: ToolContext, text: str) -> str:
        """Encode text as Base64.

        Args:
            text: Input text.
        """
        return base64.b64encode(text.encode()).decode()

    @reg.tool()
    def base64_decode(ctx: ToolContext, data: str) -> str:
        """Decode Base64 into text.

        Args:
            data: Base64 string.
        """
        try:
            return base64.b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")
        except ValueError as exc:
            raise ToolError(f"Invalid Base64: {exc}") from exc

    @reg.tool()
    def url_encode(ctx: ToolContext, text: str) -> str:
        """Percent-encode text for use in a URL.

        Args:
            text: Input text.
        """
        return urllib.parse.quote(text, safe="")

    @reg.tool()
    def url_decode(ctx: ToolContext, text: str) -> str:
        """Decode a percent-encoded URL string.

        Args:
            text: Encoded text.
        """
        return urllib.parse.unquote_plus(text)

    @reg.tool()
    def hash_text(ctx: ToolContext, text: str, algorithm: HashAlgo = "sha256") -> str:
        """Hash a text.

        Args:
            text: Input text.
            algorithm: Hash algorithm.
        """
        return hashlib.new(algorithm, text.encode()).hexdigest()

    @reg.tool()
    def hash_file(ctx: ToolContext, path: str, algorithm: HashAlgo = "sha256") -> str:
        """Checksum of a workspace file (verify downloads).

        Args:
            path: Relative path in the workspace.
            algorithm: Hash algorithm.
        """
        h = hashlib.new(algorithm)
        with resolve_in_workspace(ctx, path).open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    @reg.tool()
    def generate_password(ctx: ToolContext, length: int = 20, symbols: bool = True) -> str:
        """Generate a cryptographically secure password.

        Args:
            length: Characters (8-128).
            symbols: Include punctuation.
        """
        length = max(8, min(length, 128))
        alphabet = string.ascii_letters + string.digits + ("!@#$%^&*-_=+?" if symbols else "")
        while True:
            pw = "".join(secrets.choice(alphabet) for _ in range(length))
            if any(c.isdigit() for c in pw) and any(c.isupper() for c in pw):
                return pw

    @reg.tool()
    def generate_passphrase(ctx: ToolContext, words: int = 5) -> str:
        """Generate an easy-to-remember random passphrase.

        Args:
            words: Number of words (4-10).
        """
        pool = ("sol luna rio mar nube roca fuego hoja tigre gato perro lobo cielo verde rojo "
                "azul piano cafe tren barco llave libro mango coco lima menta selva nieve "
                "trueno cometa faro puente torre jardin bosque arena vela").split()
        return "-".join(secrets.choice(pool) for _ in range(max(4, min(words, 10)))) + \
            str(secrets.randbelow(100))

    @reg.tool()
    def password_strength(ctx: ToolContext, password: str) -> str:
        """Estimate a password's strength (entropy in bits). The password is not stored.

        Args:
            password: Password to evaluate.
        """
        bits = password_entropy(password)
        label = "very weak" if bits < 28 else "weak" if bits < 36 else "reasonable" \
            if bits < 60 else "strong" if bits < 128 else "very strong"
        return f"~{bits:.0f} bits: {label}"

    @reg.tool()
    def generate_uuid(ctx: ToolContext, count: int = 1) -> str:
        """Generate random UUID v4 identifiers.

        Args:
            count: How many.
        """
        return "\n".join(str(uuid.uuid4()) for _ in range(max(1, min(count, 50))))

    @reg.tool()
    def jwt_decode(ctx: ToolContext, token: str) -> str:
        """Decode a JWT's header and payload (no signature verification) to inspect claims.

        Args:
            token: The JWT.
        """
        parts = token.split(".")
        if len(parts) < 2:
            raise ToolError("Not a JWT")
        out = {}
        for name, part in zip(("header", "payload"), parts[:2], strict=True):
            raw = base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
            out[name] = json.loads(raw)
        return json.dumps(out, indent=2)

    @reg.tool()
    def hex_encode(ctx: ToolContext, text: str, decode: bool = False) -> str:
        """Convert text to hexadecimal, or hex back to text.

        Args:
            text: Input.
            decode: True to decode hex into text.
        """
        if decode:
            return bytes.fromhex(text.replace(" ", "")).decode("utf-8", "replace")
        return text.encode().hex()

    @reg.tool()
    def html_escape(ctx: ToolContext, text: str, unescape: bool = False) -> str:
        """Escape (or unescape) HTML special characters.

        Args:
            text: Input.
            unescape: True to convert entities back to characters.
        """
        return html.unescape(text) if unescape else html.escape(text)
