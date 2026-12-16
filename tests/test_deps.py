from pathlib import Path

from openvision.deps import analyze_python, imported_modules


def test_imported_modules_ignores_relative() -> None:
    src = "import os, numpy as np\nfrom PIL import Image\nfrom . import sibling\n"
    assert imported_modules(src) == {"os", "numpy", "PIL"}


def test_analyze_maps_pip_names(tmp_path: Path) -> None:
    f = tmp_path / "app.py"
    (tmp_path / "helpers.py").write_text("x = 1")
    f.write_text("import cv2\nimport helpers\nimport json\nimport not_a_pkg_qq\n")
    report = analyze_python(f)
    assert "helpers" not in report.missing_modules and "json" not in report.missing_modules
    assert "not_a_pkg_qq" in report.missing_modules
    if "cv2" in report.missing_modules:
        assert "opencv-python" in report.pip_packages
