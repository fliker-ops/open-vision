"""Smoke tests for every offline toolkit, run against a real temporary workspace."""

import json
import shutil

import pytest

from openvision.tools import default_registry
from openvision.tools.base import ToolError
from openvision.tools.selection import CORE_TOOLKITS, search_tools, select_tools


@pytest.fixture(scope="module")
def reg():
    return default_registry(load_plugins=False)


def call(reg, ctx, tool_name, **kw):
    return reg.get(tool_name)(ctx, **kw)


def test_more_than_150_tools_with_valid_schemas(reg) -> None:
    assert len(reg) >= 150
    names = [t.name for t in reg.all()]
    assert len(names) == len(set(names))
    for t in reg.all():
        assert t.description, t.name
        assert t.parameters["type"] == "object"
        assert set(t.parameters["required"]) <= set(t.parameters["properties"])


def test_dynamic_selection(reg) -> None:
    core = select_tools(reg, "hola")
    assert "write_file" in core and "calculate" not in core
    git = select_tools(reg, "haz un commit en mi repositorio")
    assert "git_commit" in git
    money = select_tools(reg, "convierte 100 dólares a euros")
    assert "currency_convert" in money
    assert "currency_convert" in search_tools(reg, "convert currency")
    assert {"files", "meta"} <= CORE_TOOLKITS


def test_text(reg, ctx) -> None:
    assert call(reg, ctx, "change_case", text="hola mundo feliz", case="camel") == \
        "holaMundoFeliz"
    assert call(reg, ctx, "slugify", text="¡Hola Mundo!") == "hola-mundo"
    assert "a@b.com" in call(reg, ctx, "extract_emails", text="mail a@b.com, x")
    assert call(reg, ctx, "dedupe_lines", text="a\nb\na") == "a\nb"
    assert call(reg, ctx, "sort_lines", text="10 x\n2 y", numeric=True) == "2 y\n10 x"
    assert "words: 3" in call(reg, ctx, "text_stats", text="uno dos tres")
    assert "+b" in call(reg, ctx, "text_diff", original="a", changed="b")


def test_math(reg, ctx) -> None:
    assert call(reg, ctx, "calculate", expression="2^10 + sqrt(16)") == "1028.0" or \
        call(reg, ctx, "calculate", expression="2^10 + sqrt(16)") == "1028"
    with pytest.raises(ToolError):
        call(reg, ctx, "calculate", expression="__import__('os')")
    assert "62.1371" in call(reg, ctx, "unit_convert", value=100, from_unit="km",
                             to_unit="mi")
    assert "212" in call(reg, ctx, "unit_convert", value=100, from_unit="c", to_unit="f")
    assert call(reg, ctx, "base_convert", number="255", to_base=16) == "ff"
    assert call(reg, ctx, "roman_numeral", value="2024") == "MMXXIV"
    assert call(reg, ctx, "roman_numeral", value="MMXXIV") == "2024"
    assert "2 × 2 × 3" in call(reg, ctx, "factorize", n=12)
    assert "is prime" in call(reg, ctx, "is_prime", n=97)
    assert "x1 = 3, x2 = 2" in call(reg, ctx, "solve_quadratic", a=1, b=-5, c=6)
    assert "monthly payment" in call(reg, ctx, "loan_payment", amount=10000,
                                     annual_rate_percent=6, years=5)


def test_time(reg, ctx) -> None:
    assert call(reg, ctx, "days_between", start="2026-01-01", end="2026-12-25").startswith(
        "358 days")
    assert call(reg, ctx, "weekday_of", date="2026-12-16") == "Wednesday"
    assert "2026-01-01" in call(reg, ctx, "add_to_date", date="2025-12-31", days=1)
    assert "UTC" in call(reg, ctx, "convert_timezone", time="2026-01-01 12:00",
                         from_zone="America/El_Salvador", to_zone="UTC")


def test_crypto(reg, ctx) -> None:
    enc = call(reg, ctx, "base64_encode", text="visión")
    assert call(reg, ctx, "base64_decode", data=enc) == "visión"
    assert call(reg, ctx, "hash_text", text="abc").startswith("ba7816bf")
    assert len(call(reg, ctx, "generate_password", length=24)) == 24
    assert "very weak" in call(reg, ctx, "password_strength", password="123")
    token = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.sig"
    assert json.loads(call(reg, ctx, "jwt_decode", token=token))["payload"]["sub"] == "123"


def test_data_and_files(reg, ctx) -> None:
    call(reg, ctx, "write_file", path="d/people.csv", content="name,age\nAna,30\nLuis,40\n")
    assert "2 rows × 2 columns" in call(reg, ctx, "csv_preview", path="d/people.csv")
    assert "mean 35" in call(reg, ctx, "csv_column_stats", path="d/people.csv", column="age")
    call(reg, ctx, "csv_to_json", path="d/people.csv", output="d/people.json")
    data = call(reg, ctx, "read_file", path="d/people.json")
    assert json.loads(data)[1]["name"] == "Luis"
    assert call(reg, ctx, "json_query", text=data, path="[0].age") == '"30"'
    assert "~ a: 1 -> 2" in call(reg, ctx, "compare_json", first='{"a":1}', second='{"a":2}')
    call(reg, ctx, "copy_file", source="d/people.csv", destination="d/copy.csv")
    assert "d/copy.csv" in call(reg, ctx, "find_duplicates", folder="d")
    assert "people.csv" in call(reg, ctx, "file_tree", folder="d")
    assert "Ana" in call(reg, ctx, "search_in_files", text="ana", folder="d")
    call(reg, ctx, "zip_folder", folder="d")
    assert "entries" in call(reg, ctx, "unzip", path="d.zip", destination="d2")
    call(reg, ctx, "delete_file", path="d2")
    assert (ctx.config.workspace / ".trash").exists()
    call(reg, ctx, "replace_in_file", path="d/copy.csv", old="Ana", new="Eva")
    assert "Eva" in call(reg, ctx, "read_file", path="d/copy.csv")


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_dev(reg, ctx) -> None:
    out = call(reg, ctx, "scaffold_python_project", name="demo-app", description="Demo")
    assert "Created demo-app/" in out
    call(reg, ctx, "git_init", repo="demo-app")
    assert "main" in call(reg, ctx, "git_status", repo="demo-app")
    assert "def main()" in call(reg, ctx, "python_outline", path="demo-app/src/demo_app/main.py")
    call(reg, ctx, "write_file", path="demo-app/x.py", content="import requests  # TODO: x\n")
    assert "requests" in call(reg, ctx, "generate_requirements", folder="demo-app")
    assert "TODO" in call(reg, ctx, "find_todos", folder="demo-app")
    assert "Python" in call(reg, ctx, "count_lines_of_code", folder="demo-app")


def test_productivity(reg, ctx) -> None:
    call(reg, ctx, "task_add", title="Subir Vision a GitHub", priority=1)
    call(reg, ctx, "task_add", title="Probar el ojo")
    assert "🔴 #1" in call(reg, ctx, "task_list")
    call(reg, ctx, "task_done", task_id=1)
    assert "#1" not in call(reg, ctx, "task_list")
    call(reg, ctx, "list_add", list_name="compras", items=["leche", "pan"])
    assert "• pan" in call(reg, ctx, "list_show", list_name="compras")
    call(reg, ctx, "note_save", title="Idea", body="Visión con ojo animado")
    assert "ojo" in call(reg, ctx, "note_search", query="ojo")
    assert "streak 1" in call(reg, ctx, "habit_log", habit="leer")


def test_media(reg, ctx) -> None:
    pytest.importorskip("PIL")
    from PIL import Image

    path = ctx.config.workspace / "img.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (400, 200), (30, 144, 255)).save(path)
    assert "400×200" in call(reg, ctx, "image_info", path="img.png")
    assert "(100×50)" in call(reg, ctx, "resize_image", path="img.png", width=100)
    assert "#1e90ff" in call(reg, ctx, "image_palette", path="img.png", colors=2)
    assert "HSL 210°" in call(reg, ctx, "color_convert", color="#1e90ff")


def test_meta_find_tools_enables(reg, ctx) -> None:
    out = call(reg, ctx, "find_tools", query="weather forecast")
    assert "weather" in out and "weather" in ctx.activated_tools
