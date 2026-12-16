"""Find what a piece of code needs and install it only with the user's permission."""

from __future__ import annotations

import ast
import importlib.util
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from openvision.safety.permissions import PermissionManager, Risk

# import name -> PyPI distribution name, for the common cases where they differ.
PIP_NAMES: dict[str, str] = {
    "cv2": "opencv-python", "PIL": "Pillow", "sklearn": "scikit-learn", "yaml": "PyYAML",
    "bs4": "beautifulsoup4", "dateutil": "python-dateutil", "dotenv": "python-dotenv",
    "serial": "pyserial", "Crypto": "pycryptodome", "skimage": "scikit-image",
    "attr": "attrs", "magic": "python-magic", "docx": "python-docx", "pptx": "python-pptx",
    "fitz": "PyMuPDF", "OpenGL": "PyOpenGL", "usb": "pyusb", "jwt": "PyJWT",
    "telegram": "python-telegram-bot", "discord": "discord.py", "speech_recognition":
    "SpeechRecognition", "win32api": "pywin32", "googleapiclient": "google-api-python-client",
}

# Executable -> package id per platform package manager.
SYSTEM_PACKAGES: dict[str, dict[str, str]] = {
    "git": {"winget": "Git.Git", "brew": "git", "apt": "git"},
    "node": {"winget": "OpenJS.NodeJS.LTS", "brew": "node", "apt": "nodejs"},
    "ffmpeg": {"winget": "Gyan.FFmpeg", "brew": "ffmpeg", "apt": "ffmpeg"},
    "ollama": {"winget": "Ollama.Ollama", "brew": "ollama", "apt": ""},
    "code": {"winget": "Microsoft.VisualStudioCode", "brew": "visual-studio-code", "apt": ""},
}


@dataclass
class DependencyReport:
    missing_modules: list[str] = field(default_factory=list)
    syntax_error: str | None = None

    @property
    def pip_packages(self) -> list[str]:
        return [PIP_NAMES.get(m, m) for m in self.missing_modules]

    @property
    def ok(self) -> bool:
        return not self.missing_modules and not self.syntax_error


def imported_modules(source: str) -> set[str]:
    tree = ast.parse(source)
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods.add(node.module.split(".")[0])
    return mods


def analyze_python(path: Path) -> DependencyReport:
    source = path.read_text(encoding="utf-8")
    try:
        mods = imported_modules(source)
    except SyntaxError as exc:
        return DependencyReport(syntax_error=f"line {exc.lineno}: {exc.msg}")
    local = {p.stem for p in path.parent.glob("*.py")} | {
        p.name for p in path.parent.iterdir() if p.is_dir()
    }
    stdlib = set(sys.stdlib_module_names)
    missing = sorted(
        m for m in mods
        if m not in stdlib and m not in local and importlib.util.find_spec(m) is None
    )
    return DependencyReport(missing_modules=missing)


def system_package_manager() -> str | None:
    system = platform.system()
    if system == "Windows" and shutil.which("winget"):
        return "winget"
    if system == "Darwin" and shutil.which("brew"):
        return "brew"
    if shutil.which("apt-get"):
        return "apt"
    return None


class DependencyManager:
    def __init__(self, permissions: PermissionManager, timeout: int = 600) -> None:
        self.permissions = permissions
        self.timeout = timeout

    def install_python(self, packages: list[str], reason: str = "") -> tuple[bool, str]:
        if not packages:
            return True, "Nothing to install."
        cmd = [sys.executable, "-m", "pip", "install", *packages]
        detail = f"{reason}\n$ {' '.join(cmd)}".strip()
        if not self.permissions.request("Install Python packages", detail, Risk.CONFIRM):
            return False, f"User declined installing: {', '.join(packages)}"
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
        tail = (proc.stdout + proc.stderr)[-1500:]
        return proc.returncode == 0, tail

    def install_system(self, executable: str) -> tuple[bool, str]:
        if shutil.which(executable):
            return True, f"{executable} is already installed."
        manager = system_package_manager()
        pkg = SYSTEM_PACKAGES.get(executable, {}).get(manager or "", "")
        if not manager or not pkg:
            return False, (f"I don't know how to install '{executable}' automatically here. "
                           "Please install it manually.")
        cmd = {
            "winget": ["winget", "install", "-e", "--id", pkg],
            "brew": ["brew", "install", pkg],
            "apt": ["sudo", "apt-get", "install", "-y", pkg],
        }[manager]
        if not self.permissions.request("Install system tool", "$ " + " ".join(cmd),
                                        Risk.CONFIRM):
            return False, f"User declined installing {executable}."
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
        return proc.returncode == 0, (proc.stdout + proc.stderr)[-1500:]
