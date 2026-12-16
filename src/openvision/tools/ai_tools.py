"""Language tools that delegate a focused sub-task to the configured model."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from openvision.llm.base import Message
from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from openvision.context import ToolContext


def _ask(ctx: ToolContext, instruction: str, content: str) -> str:
    if ctx.llm is None:
        raise ToolError("No model configured.")
    resp = ctx.llm.chat([Message(role="user", content=f"{instruction}\n\n---\n{content}")],
                        system="You are a precise writing and coding assistant. Output only "
                               "the requested result, with no preamble.")
    return resp.text.strip()


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def translate(ctx: ToolContext, text: str, target_language: str) -> str:
        """Translate text into another language, keeping tone and formatting.

        Args:
            text: Text to translate.
            target_language: e.g. "English", "francés".
        """
        return _ask(ctx, f"Translate into {target_language}.", text)

    @reg.tool()
    def summarize(ctx: ToolContext, text: str,
                  style: Literal["bullets", "paragraph", "tldr"] = "bullets") -> str:
        """Summarise a long text.

        Args:
            text: Text to summarise.
            style: Output style.
        """
        return _ask(ctx, f"Summarise this as {style}. Keep names, numbers and decisions.", text)

    @reg.tool()
    def summarize_file(ctx: ToolContext, path: str) -> str:
        """Summarise a text or code file from the workspace.

        Args:
            path: Relative path.
        """
        text = resolve_in_workspace(ctx, path).read_text(encoding="utf-8", errors="replace")
        return _ask(ctx, "Summarise this file: purpose, key parts, anything notable.",
                    text[:100_000])

    @reg.tool()
    def explain_code(ctx: ToolContext, code: str, level: str = "beginner") -> str:
        """Explain what a piece of code does, step by step.

        Args:
            code: Source code.
            level: Audience: beginner, intermediate or expert.
        """
        return _ask(ctx, f"Explain this code for a {level}, step by step, in the user's "
                         "language.", code)

    @reg.tool()
    def proofread(ctx: ToolContext, text: str) -> str:
        """Fix spelling, grammar and punctuation without changing the meaning.

        Args:
            text: Text to correct.
        """
        return _ask(ctx, "Correct spelling, grammar and punctuation. Return only the "
                         "corrected text.", text)

    @reg.tool()
    def rewrite_tone(ctx: ToolContext, text: str,
                     tone: Literal["formal", "friendly", "concise", "persuasive",
                                   "professional"]) -> str:
        """Rewrite text in a different tone.

        Args:
            text: Original text.
            tone: Desired tone.
        """
        return _ask(ctx, f"Rewrite in a {tone} tone, same language.", text)

    @reg.tool()
    def brainstorm(ctx: ToolContext, topic: str, count: int = 10) -> str:
        """Generate a list of creative ideas about a topic.

        Args:
            topic: What to brainstorm about.
            count: Number of ideas.
        """
        return _ask(ctx, f"Give {count} varied, concrete ideas as a numbered list.", topic)

    @reg.tool()
    def write_commit_message(ctx: ToolContext, repo: str = ".") -> str:
        """Write a conventional commit message for the current uncommitted git changes.

        Args:
            repo: Relative repository folder.
        """
        from openvision.tools.dev_tools import _git

        diff = _git(ctx, repo, "diff", "HEAD", check=False)[:40_000]
        if not diff.strip():
            return "No changes to describe."
        return _ask(ctx, "Write a Conventional Commits message (subject ≤ 72 chars, then a "
                         "short body) for this diff.", diff)

    @reg.tool()
    def add_docstrings(ctx: ToolContext, path: str) -> str:
        """Return a version of a Python file with docstrings added to undocumented functions
        (does not modify the file; write it back with write_file if the user agrees).

        Args:
            path: Relative .py path.
        """
        code = resolve_in_workspace(ctx, path).read_text(encoding="utf-8")
        return _ask(ctx, "Add concise Google-style docstrings to every function and class "
                         "that lacks one. Return the full file only.", code)
