"""File management inside the workspace. Deletions go to a recoverable .trash folder."""

from __future__ import annotations

import fnmatch
import hashlib
import shutil
import time
import zipfile
from collections import defaultdict
from typing import TYPE_CHECKING

from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from openvision.context import ToolContext

CODE_EXT = {".py": "Python", ".js": "JavaScript", ".ts": "TypeScript", ".html": "HTML",
            ".css": "CSS", ".java": "Java", ".c": "C", ".cpp": "C++", ".cs": "C#",
            ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".sh": "Shell",
            ".md": "Markdown", ".json": "JSON", ".sql": "SQL", ".kt": "Kotlin",
            ".swift": "Swift"}


def _human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def copy_file(ctx: ToolContext, source: str, destination: str) -> str:
        """Copy a file or folder inside the workspace.

        Args:
            source: Relative source path.
            destination: Relative destination path.
        """
        src, dst = resolve_in_workspace(ctx, source), resolve_in_workspace(ctx, destination)
        if dst.exists():
            raise ToolError(f"{destination} already exists")
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
        return f"Copied {source} -> {destination}"

    @reg.tool()
    def move_file(ctx: ToolContext, source: str, destination: str) -> str:
        """Move or rename a file or folder inside the workspace.

        Args:
            source: Relative source path.
            destination: Relative destination path.
        """
        src, dst = resolve_in_workspace(ctx, source), resolve_in_workspace(ctx, destination)
        if dst.exists():
            raise ToolError(f"{destination} already exists")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(src, dst)
        return f"Moved {source} -> {destination}"

    @reg.tool(risk=Risk.CONFIRM)
    def delete_file(ctx: ToolContext, path: str) -> str:
        """Move a workspace file or folder to the recoverable .trash folder (asks first).

        Args:
            path: Relative path.
        """
        target = resolve_in_workspace(ctx, path)
        if not target.exists():
            raise ToolError(f"No such path: {path}")
        if not ctx.permissions.request("Delete", str(target), Risk.CONFIRM):
            raise ToolError("User declined.")
        trash = resolve_in_workspace(ctx, ".trash")
        trash.mkdir(exist_ok=True)
        shutil.move(target, trash / f"{int(time.time())}_{target.name}")
        return f"Moved {path} to .trash (recoverable)"

    @reg.tool()
    def make_folder(ctx: ToolContext, path: str) -> str:
        """Create a folder (and parents) in the workspace.

        Args:
            path: Relative folder path.
        """
        resolve_in_workspace(ctx, path).mkdir(parents=True, exist_ok=True)
        return f"Created {path}/"

    @reg.tool()
    def file_info(ctx: ToolContext, path: str) -> str:
        """Size, type and modification date of a workspace file or folder.

        Args:
            path: Relative path.
        """
        p = resolve_in_workspace(ctx, path)
        if not p.exists():
            raise ToolError(f"No such path: {path}")
        size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() \
            else p.stat().st_size
        kind = "folder" if p.is_dir() else (p.suffix or "file")
        return (f"type: {kind}\nsize: {_human(size)}\nmodified: "
                f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(p.stat().st_mtime))}")

    @reg.tool()
    def find_files(ctx: ToolContext, pattern: str = "*", folder: str = ".") -> str:
        """Find workspace files by name pattern, e.g. "*.py" or "*report*".

        Args:
            pattern: Glob pattern matched against file names.
            folder: Relative folder to search.
        """
        root = resolve_in_workspace(ctx, folder)
        base = ctx.config.workspace.expanduser().resolve()
        hits = [p.relative_to(base).as_posix() for p in root.rglob("*")
                if p.is_file() and fnmatch.fnmatch(p.name.lower(), pattern.lower())]
        return "\n".join(hits[:200]) or "No files found."

    @reg.tool()
    def search_in_files(ctx: ToolContext, text: str, folder: str = ".",
                        pattern: str = "*") -> str:
        """Search for text inside workspace files (like grep), showing file:line.

        Args:
            text: Text to find (case-insensitive).
            folder: Relative folder.
            pattern: Only files matching this glob.
        """
        root = resolve_in_workspace(ctx, folder)
        base = ctx.config.workspace.expanduser().resolve()
        needle, out = text.lower(), []
        for p in root.rglob("*"):
            if not p.is_file() or not fnmatch.fnmatch(p.name, pattern) or \
                    p.stat().st_size > 2_000_000:
                continue
            try:
                for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                    if needle in line.lower():
                        out.append(f"{p.relative_to(base).as_posix()}:{i}: {line.strip()[:160]}")
            except (UnicodeDecodeError, OSError):
                continue
            if len(out) >= 200:
                break
        return "\n".join(out) or "No matches."

    @reg.tool()
    def file_tree(ctx: ToolContext, folder: str = ".", depth: int = 3) -> str:
        """Draw a folder as a tree.

        Args:
            folder: Relative folder.
            depth: Maximum depth.
        """
        root = resolve_in_workspace(ctx, folder)
        lines = [root.name + "/"]

        def walk(d, prefix: str, level: int) -> None:  # type: ignore[no-untyped-def]
            if level > depth:
                return
            items = sorted((p for p in d.iterdir() if not p.name.startswith(".")),
                           key=lambda p: (p.is_file(), p.name.lower()))[:50]
            for i, p in enumerate(items):
                last = i == len(items) - 1
                lines.append(f"{prefix}{'└── ' if last else '├── '}{p.name}"
                             f"{'/' if p.is_dir() else ''}")
                if p.is_dir():
                    walk(p, prefix + ("    " if last else "│   "), level + 1)

        walk(root, "", 1)
        return "\n".join(lines[:400])

    @reg.tool()
    def zip_folder(ctx: ToolContext, folder: str, output: str = "") -> str:
        """Compress a workspace folder into a .zip.

        Args:
            folder: Relative folder.
            output: Relative zip path (default: <folder>.zip).
        """
        src = resolve_in_workspace(ctx, folder)
        dst = resolve_in_workspace(ctx, output or f"{folder.rstrip('/')}.zip")
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in src.rglob("*"):
                if p.is_file():
                    zf.write(p, p.relative_to(src.parent))
        return f"Created {dst.name} ({_human(dst.stat().st_size)})"

    @reg.tool()
    def unzip(ctx: ToolContext, path: str, destination: str = "") -> str:
        """Extract a .zip inside the workspace (rejects entries that would escape it).

        Args:
            path: Relative zip path.
            destination: Relative folder (default: next to the zip).
        """
        src = resolve_in_workspace(ctx, path)
        dst = resolve_in_workspace(ctx, destination or src.stem)
        with zipfile.ZipFile(src) as zf:
            for member in zf.namelist():
                if not (dst / member).resolve().is_relative_to(dst.resolve()):
                    raise ToolError(f"Unsafe entry in zip: {member}")
            zf.extractall(dst)
            return f"Extracted {len(zf.namelist())} entries to {dst.name}/"

    @reg.tool()
    def count_lines_of_code(ctx: ToolContext, folder: str = ".") -> str:
        """Count files and lines of code per language in a workspace folder.

        Args:
            folder: Relative folder.
        """
        stats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for p in resolve_in_workspace(ctx, folder).rglob("*"):
            lang = CODE_EXT.get(p.suffix.lower())
            if lang and p.is_file() and ".venv" not in p.parts:
                try:
                    n = sum(1 for line in p.open(encoding="utf-8") if line.strip())
                except (UnicodeDecodeError, OSError):
                    continue
                stats[lang][0] += 1
                stats[lang][1] += n
        rows = sorted(stats.items(), key=lambda kv: -kv[1][1])
        return "\n".join(f"{lang}: {f} files, {n} lines" for lang, (f, n) in rows) or "No code."

    @reg.tool()
    def find_duplicates(ctx: ToolContext, folder: str = ".") -> str:
        """Find duplicate files (same content) in a workspace folder.

        Args:
            folder: Relative folder.
        """
        by_hash: dict[str, list[str]] = defaultdict(list)
        base = ctx.config.workspace.expanduser().resolve()
        for p in resolve_in_workspace(ctx, folder).rglob("*"):
            if p.is_file() and p.stat().st_size < 200_000_000:
                by_hash[hashlib.sha256(p.read_bytes()).hexdigest()].append(
                    p.relative_to(base).as_posix())
        groups = [g for g in by_hash.values() if len(g) > 1]
        return "\n\n".join("\n".join(g) for g in groups) or "No duplicates."

    @reg.tool()
    def largest_files(ctx: ToolContext, folder: str = ".", top: int = 10) -> str:
        """List the biggest files in a workspace folder.

        Args:
            folder: Relative folder.
            top: How many.
        """
        base = ctx.config.workspace.expanduser().resolve()
        files = [(p.stat().st_size, p) for p in resolve_in_workspace(ctx, folder).rglob("*")
                 if p.is_file()]
        files.sort(reverse=True)
        return "\n".join(f"{_human(s)}  {p.relative_to(base).as_posix()}" for s, p in files[:top]) \
            or "No files."

    @reg.tool()
    def append_to_file(ctx: ToolContext, path: str, content: str) -> str:
        """Append text to the end of a workspace file (creates it if needed).

        Args:
            path: Relative path.
            content: Text to add.
        """
        target = resolve_in_workspace(ctx, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(content)
        return f"Appended {len(content)} chars to {path}"

    @reg.tool()
    def replace_in_file(ctx: ToolContext, path: str, old: str, new: str) -> str:
        """Replace an exact snippet in a workspace file (it must appear exactly once).

        Args:
            path: Relative path.
            old: Exact text to replace.
            new: Replacement text.
        """
        target = resolve_in_workspace(ctx, path)
        text = target.read_text(encoding="utf-8")
        count = text.count(old)
        if count != 1:
            raise ToolError(f"Snippet found {count} times; it must be unique")
        target.write_text(text.replace(old, new), encoding="utf-8")
        return f"Updated {path}"
