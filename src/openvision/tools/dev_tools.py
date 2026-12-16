"""Developer tools: git, virtual environments, tests, project scaffolding, code insight."""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
import sys
from typing import TYPE_CHECKING, Literal

from openvision.deps import PIP_NAMES, imported_modules
from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from pathlib import Path

    from openvision.context import ToolContext

GITIGNORES = {
    "python": "__pycache__/\n*.py[cod]\n.venv/\nvenv/\n.env\ndist/\nbuild/\n*.egg-info/\n"
              ".pytest_cache/\n.mypy_cache/\n.ruff_cache/\n.coverage\n",
    "node": "node_modules/\ndist/\n.env\nnpm-debug.log*\n.DS_Store\ncoverage/\n",
    "general": ".DS_Store\nThumbs.db\n.env\n*.log\n.idea/\n.vscode/\n",
}

MIT = """MIT License

Copyright (c) {year} {owner}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def _git(ctx: ToolContext, repo: str, *args: str, check: bool = True) -> str:
    if not shutil.which("git"):
        raise ToolError("git is not installed. Use install_system_tool('git') to offer it.")
    cwd = resolve_in_workspace(ctx, repo)
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60)
    if check and proc.returncode != 0:
        raise ToolError(proc.stderr.strip() or proc.stdout.strip())
    return (proc.stdout + proc.stderr).strip()


def _venv_python(folder: Path) -> Path:
    win = folder / ".venv" / "Scripts" / "python.exe"
    return win if win.exists() else folder / ".venv" / "bin" / "python"


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def git_status(ctx: ToolContext, repo: str = ".") -> str:
        """Show branch and changed files of a git repository in the workspace.

        Args:
            repo: Relative folder of the repository.
        """
        return _git(ctx, repo, "status", "--short", "--branch") or "Clean."

    @reg.tool()
    def git_init(ctx: ToolContext, repo: str) -> str:
        """Initialise a git repository in a workspace folder (adds a .gitignore if missing).

        Args:
            repo: Relative folder.
        """
        folder = resolve_in_workspace(ctx, repo)
        folder.mkdir(parents=True, exist_ok=True)
        out = _git(ctx, repo, "init", "-b", "main")
        if not (folder / ".gitignore").exists():
            (folder / ".gitignore").write_text(GITIGNORES["python"] + GITIGNORES["general"])
        return out

    @reg.tool(risk=Risk.CONFIRM)
    def git_commit(ctx: ToolContext, repo: str, message: str) -> str:
        """Stage every change and commit it (asks the user first).

        Args:
            repo: Relative folder of the repository.
            message: Commit message.
        """
        if not ctx.permissions.request("git commit", f"{repo}: {message}", Risk.CONFIRM):
            raise ToolError("User declined.")
        _git(ctx, repo, "add", "-A")
        return _git(ctx, repo, "commit", "-m", message)

    @reg.tool()
    def git_log(ctx: ToolContext, repo: str = ".", count: int = 10) -> str:
        """Recent commits of a repository.

        Args:
            repo: Relative folder.
            count: Number of commits.
        """
        return _git(ctx, repo, "log", f"-{max(1, min(count, 100))}",
                    "--pretty=format:%h %ad %s", "--date=short")

    @reg.tool()
    def git_diff(ctx: ToolContext, repo: str = ".", staged: bool = False) -> str:
        """Show uncommitted changes.

        Args:
            repo: Relative folder.
            staged: Show staged changes instead.
        """
        out = _git(ctx, repo, "diff", *(["--staged"] if staged else []), "--stat", "-p")
        return out[:15000] or "No changes."

    @reg.tool()
    def git_branches(ctx: ToolContext, repo: str = ".") -> str:
        """List branches of a repository.

        Args:
            repo: Relative folder.
        """
        return _git(ctx, repo, "branch", "-a", "-vv")

    @reg.tool()
    def git_new_branch(ctx: ToolContext, repo: str, name: str) -> str:
        """Create and switch to a new branch.

        Args:
            repo: Relative folder.
            name: Branch name.
        """
        if not re.fullmatch(r"[\w./-]+", name):
            raise ToolError("Invalid branch name")
        return _git(ctx, repo, "switch", "-c", name)

    @reg.tool(risk=Risk.CONFIRM)
    def create_venv(ctx: ToolContext, folder: str) -> str:
        """Create a Python virtual environment (.venv) in a project folder (asks first).

        Args:
            folder: Relative project folder.
        """
        target = resolve_in_workspace(ctx, folder)
        if not ctx.permissions.request("Create virtual environment", str(target / ".venv"),
                                       Risk.CONFIRM):
            raise ToolError("User declined.")
        subprocess.run([sys.executable, "-m", "venv", str(target / ".venv")], check=True,
                       timeout=300)
        return f"Created {target / '.venv'}"

    @reg.tool()
    def pip_list(ctx: ToolContext, filter: str = "") -> str:
        """List installed Python packages in Vision's environment.

        Args:
            filter: Only packages containing this text.
        """
        out = subprocess.run([sys.executable, "-m", "pip", "list", "--format=freeze"],
                             capture_output=True, text=True, timeout=120).stdout
        lines = [x for x in out.splitlines() if filter.lower() in x.lower()]
        return "\n".join(lines[:300]) or "None."

    @reg.tool()
    def python_outline(ctx: ToolContext, path: str) -> str:
        """Outline of a Python file: classes, functions, their arguments and docstrings.

        Args:
            path: Relative .py path.
        """
        tree = ast.parse(resolve_in_workspace(ctx, path).read_text(encoding="utf-8"))
        lines: list[str] = []

        def visit(nodes: list[ast.stmt], indent: str) -> None:
            for n in nodes:
                if isinstance(n, ast.ClassDef):
                    lines.append(f"{indent}class {n.name}  (line {n.lineno})")
                    visit(n.body, indent + "  ")
                elif isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef):
                    args = ", ".join(a.arg for a in n.args.args)
                    doc = (ast.get_docstring(n) or "").split("\n")[0][:70]
                    lines.append(f"{indent}def {n.name}({args})  (line {n.lineno}) {doc}")

        visit(tree.body, "")
        return "\n".join(lines) or "No classes or functions."

    @reg.tool(risk=Risk.CONFIRM)
    def run_tests(ctx: ToolContext, folder: str = ".") -> str:
        """Run a project's pytest suite (asks first, installs pytest with permission).

        Args:
            folder: Relative project folder.
        """
        target = resolve_in_workspace(ctx, folder)
        if not ctx.permissions.request("Run tests", f"pytest in {target}", Risk.CONFIRM):
            raise ToolError("User declined.")
        import importlib.util

        if importlib.util.find_spec("pytest") is None:
            ok, log = ctx.deps.install_python(["pytest"], "Needed to run the tests")
            if not ok:
                raise ToolError(log)
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=target,
                              capture_output=True, text=True, timeout=600)
        return (proc.stdout + proc.stderr)[-6000:]

    @reg.tool()
    def create_gitignore(ctx: ToolContext, folder: str,
                         kind: Literal["python", "node", "general"] = "python") -> str:
        """Write a sensible .gitignore for a project.

        Args:
            folder: Relative project folder.
            kind: Project type.
        """
        target = resolve_in_workspace(ctx, folder) / ".gitignore"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(GITIGNORES[kind] + GITIGNORES["general"], encoding="utf-8")
        return f"Wrote {target}"

    @reg.tool()
    def scaffold_python_project(ctx: ToolContext, name: str, description: str = "") -> str:
        """Create a professional Python project skeleton: src layout, tests, pyproject,
        README, .gitignore and MIT license.

        Args:
            name: Project name.
            description: One-line description.
        """
        pkg = re.sub(r"\W+", "_", name.lower()).strip("_")
        root = resolve_in_workspace(ctx, name)
        if root.exists():
            raise ToolError(f"{name} already exists")
        files = {
            f"src/{pkg}/__init__.py": f'"""{description or name}."""\n\n__version__ = "0.1.0"\n',
            f"src/{pkg}/main.py": "def main() -> None:\n    print('Hello from " + name +
                                  "')\n\n\nif __name__ == '__main__':\n    main()\n",
            "tests/test_main.py": f"from {pkg}.main import main\n\n\ndef test_main(capsys):\n"
                                  "    main()\n    assert 'Hello' in capsys.readouterr().out\n",
            "pyproject.toml": f'[project]\nname = "{name}"\nversion = "0.1.0"\n'
                              f'description = "{description}"\nrequires-python = ">=3.11"\n\n'
                              '[build-system]\nrequires = ["hatchling"]\n'
                              'build-backend = "hatchling.build"\n\n'
                              '[tool.pytest.ini_options]\npythonpath = ["src"]\n',
            "README.md": f"# {name}\n\n{description}\n\n## Run\n\n```bash\n"
                         f"python -m {pkg}.main\n```\n",
            ".gitignore": GITIGNORES["python"] + GITIGNORES["general"],
            "LICENSE": MIT.format(year=__import__("datetime").date.today().year,
                                  owner=ctx.config.user_name),
        }
        for rel, content in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        return f"Created {name}/ with {len(files)} files"

    @reg.tool()
    def find_todos(ctx: ToolContext, folder: str = ".") -> str:
        """Find TODO / FIXME / HACK comments in a project.

        Args:
            folder: Relative folder.
        """
        base = ctx.config.workspace.expanduser().resolve()
        out = []
        for p in resolve_in_workspace(ctx, folder).rglob("*"):
            if p.is_file() and p.suffix in {".py", ".js", ".ts", ".md", ".java", ".go", ".rs"}:
                for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore")
                                         .splitlines(), 1):
                    if re.search(r"\b(TODO|FIXME|HACK|XXX)\b", line):
                        out.append(f"{p.relative_to(base).as_posix()}:{i}: {line.strip()[:140]}")
        return "\n".join(out[:200]) or "No TODOs. 🎉"

    @reg.tool()
    def generate_requirements(ctx: ToolContext, folder: str) -> str:
        """Write requirements.txt from the third-party imports used in a project.

        Args:
            folder: Relative project folder.
        """
        root = resolve_in_workspace(ctx, folder)
        local = {p.stem for p in root.rglob("*.py")} | {p.name for p in root.rglob("*")
                                                         if p.is_dir()}
        mods: set[str] = set()
        for p in root.rglob("*.py"):
            if ".venv" in p.parts:
                continue
            try:
                mods |= imported_modules(p.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
        third = sorted({PIP_NAMES.get(m, m) for m in mods
                        if m not in sys.stdlib_module_names and m not in local})
        (root / "requirements.txt").write_text("\n".join(third) + "\n", encoding="utf-8")
        return "requirements.txt: " + (", ".join(third) or "(no third-party packages)")

    @reg.tool()
    def add_license(ctx: ToolContext, folder: str, owner: str = "") -> str:
        """Add an MIT LICENSE file to a project.

        Args:
            folder: Relative project folder.
            owner: Copyright holder (defaults to the user's name).
        """
        import datetime

        target = resolve_in_workspace(ctx, folder) / "LICENSE"
        target.write_text(MIT.format(year=datetime.date.today().year,
                                     owner=owner or ctx.config.user_name), encoding="utf-8")
        return f"Wrote {target}"
