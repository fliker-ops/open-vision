"""Text utilities."""

from __future__ import annotations

import difflib
import re
import textwrap
import unicodedata
from collections import Counter
from typing import TYPE_CHECKING, Literal

from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext

LOREM = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor "
         "incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud "
         "exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.")


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def text_stats(ctx: ToolContext, text: str) -> str:
        """Count characters, words, sentences and lines, and estimate reading time.

        Args:
            text: The text to analyse.
        """
        words = re.findall(r"\w+", text)
        sentences = [s for s in re.split(r"[.!?¡¿]+", text) if s.strip()]
        minutes = len(words) / 200
        return (f"characters: {len(text)}\nwords: {len(words)}\nsentences: {len(sentences)}\n"
                f"lines: {text.count(chr(10)) + 1}\nreading time: {minutes:.1f} min")

    @reg.tool()
    def change_case(ctx: ToolContext, text: str,
                    case: Literal["upper", "lower", "title", "sentence", "snake", "camel",
                                  "kebab"]) -> str:
        """Convert text to another letter case or naming style.

        Args:
            text: Input text.
            case: Target case.
        """
        words = re.findall(r"[A-Za-zÀ-ÿ0-9]+", text)
        match case:
            case "upper":
                return text.upper()
            case "lower":
                return text.lower()
            case "title":
                return text.title()
            case "sentence":
                return text[:1].upper() + text[1:].lower()
            case "snake":
                return "_".join(w.lower() for w in words)
            case "kebab":
                return "-".join(w.lower() for w in words)
            case "camel":
                return words[0].lower() + "".join(w.capitalize() for w in words[1:]) \
                    if words else ""
        raise ToolError(f"Unknown case {case}")

    @reg.tool(name="slugify")
    def slugify_tool(ctx: ToolContext, text: str) -> str:
        """Make a URL/file-name friendly slug ("¡Hola Mundo!" -> "hola-mundo").

        Args:
            text: Input text.
        """
        return slugify(text)

    @reg.tool()
    def reverse_text(ctx: ToolContext, text: str) -> str:
        """Reverse a string.

        Args:
            text: Input text.
        """
        return text[::-1]

    @reg.tool()
    def regex_find(ctx: ToolContext, pattern: str, text: str) -> str:
        """Find all matches of a regular expression in a text.

        Args:
            pattern: Python regular expression.
            text: Text to search.
        """
        try:
            matches = re.findall(pattern, text)
        except re.error as exc:
            raise ToolError(f"Invalid regex: {exc}") from exc
        return "\n".join(map(str, matches[:200])) or "No matches."

    @reg.tool()
    def regex_replace(ctx: ToolContext, pattern: str, replacement: str, text: str) -> str:
        """Replace every match of a regular expression.

        Args:
            pattern: Python regular expression.
            replacement: Replacement (supports \\1 groups).
            text: Input text.
        """
        try:
            return re.sub(pattern, replacement, text)
        except re.error as exc:
            raise ToolError(f"Invalid regex: {exc}") from exc

    @reg.tool()
    def extract_emails(ctx: ToolContext, text: str) -> str:
        """Extract unique email addresses from a text.

        Args:
            text: Input text.
        """
        found = dict.fromkeys(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", text))
        return "\n".join(found) or "None found."

    @reg.tool()
    def extract_urls(ctx: ToolContext, text: str) -> str:
        """Extract unique URLs from a text.

        Args:
            text: Input text.
        """
        found = dict.fromkeys(u.rstrip(".,)") for u in re.findall(r"https?://\S+", text))
        return "\n".join(found) or "None found."

    @reg.tool()
    def extract_numbers(ctx: ToolContext, text: str) -> str:
        """Extract every number from a text and give their sum.

        Args:
            text: Input text.
        """
        nums = [float(n.replace(",", "")) for n in re.findall(r"-?\d[\d,]*\.?\d*", text)]
        return f"numbers: {nums}\nsum: {sum(nums):g}" if nums else "None found."

    @reg.tool()
    def dedupe_lines(ctx: ToolContext, text: str) -> str:
        """Remove duplicate lines, keeping the first occurrence order.

        Args:
            text: Multi-line text.
        """
        return "\n".join(dict.fromkeys(text.splitlines()))

    @reg.tool()
    def sort_lines(ctx: ToolContext, text: str, reverse: bool = False,
                   numeric: bool = False) -> str:
        """Sort lines alphabetically or numerically.

        Args:
            text: Multi-line text.
            reverse: Descending order.
            numeric: Sort by the leading number of each line.
        """
        lines = text.splitlines()

        def key(line: str) -> tuple[float, str]:
            m = re.match(r"\s*(-?\d+\.?\d*)", line)
            return (float(m.group(1)) if numeric and m else 0.0, line.lower())

        return "\n".join(sorted(lines, key=key, reverse=reverse))

    @reg.tool()
    def wrap_text(ctx: ToolContext, text: str, width: int = 80) -> str:
        """Re-wrap text to a maximum line width.

        Args:
            text: Input text.
            width: Maximum characters per line.
        """
        return "\n".join(textwrap.fill(p, width) for p in text.split("\n\n"))

    @reg.tool()
    def text_diff(ctx: ToolContext, original: str, changed: str) -> str:
        """Show a unified diff between two texts.

        Args:
            original: First version.
            changed: Second version.
        """
        diff = difflib.unified_diff(original.splitlines(), changed.splitlines(), "original",
                                    "changed", lineterm="")
        return "\n".join(diff) or "No differences."

    @reg.tool()
    def word_frequency(ctx: ToolContext, text: str, top: int = 10) -> str:
        """List the most frequent words (ignores words of 3 letters or fewer).

        Args:
            text: Input text.
            top: How many words to show.
        """
        words = [w.lower() for w in re.findall(r"\w+", text) if len(w) > 3]
        return "\n".join(f"{w}: {n}" for w, n in Counter(words).most_common(top)) or "No words."

    @reg.tool()
    def lorem_ipsum(ctx: ToolContext, paragraphs: int = 1) -> str:
        """Generate placeholder text.

        Args:
            paragraphs: Number of paragraphs (1-10).
        """
        return "\n\n".join([LOREM] * max(1, min(paragraphs, 10)))
