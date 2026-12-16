"""Math, finance and unit tools. ``calculate`` uses a whitelisted AST evaluator, never eval()."""

from __future__ import annotations

import ast
import math
import operator
import random
import statistics
from typing import TYPE_CHECKING, Any

from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext

_OPS: dict[type, Any] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
}
_FUNCS: dict[str, Any] = {
    name: getattr(math, name) for name in (
        "sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "log", "log10", "log2", "exp",
        "floor", "ceil", "factorial", "radians", "degrees", "hypot", "gcd")
} | {"abs": abs, "round": round, "min": min, "max": max, "pi": math.pi, "e": math.e}


def safe_eval(expr: str) -> float:
    expr = expr.replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", ".")

    def ev(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ToolError("Exponent too large")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Name) and node.id in _FUNCS:
            return _FUNCS[node.id]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in _FUNCS:
            return _FUNCS[node.func.id](*[ev(a) for a in node.args])
        raise ToolError(f"Unsupported expression element: {ast.dump(node)[:60]}")

    try:
        return ev(ast.parse(expr, mode="eval"))
    except (SyntaxError, ZeroDivisionError, ValueError, OverflowError) as exc:
        raise ToolError(f"Cannot evaluate: {exc}") from exc


# factor to a base unit per dimension
UNITS: dict[str, dict[str, float]] = {
    "length": {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000, "in": 0.0254, "ft": 0.3048,
               "yd": 0.9144, "mi": 1609.344},
    "mass": {"mg": 1e-6, "g": 0.001, "kg": 1, "t": 1000, "oz": 0.028349523, "lb": 0.45359237},
    "volume": {"ml": 0.001, "l": 1, "gal": 3.785411784, "cup": 0.2365882365, "floz": 0.0295735},
    "speed": {"m/s": 1, "km/h": 1 / 3.6, "mph": 0.44704, "knot": 0.514444},
    "data": {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12, "kib": 1024, "mib": 1024**2,
             "gib": 1024**3},
    "time": {"s": 1, "min": 60, "h": 3600, "day": 86400, "week": 604800},
}


def convert_units(value: float, src: str, dst: str) -> float:
    src, dst = src.lower(), dst.lower()
    temps = {"c", "f", "k"}
    if src in temps and dst in temps:
        c = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[src]
        return {"c": c, "f": c * 9 / 5 + 32, "k": c + 273.15}[dst]
    for table in UNITS.values():
        if src in table and dst in table:
            return value * table[src] / table[dst]
    raise ToolError(f"Can't convert {src} to {dst}")


def to_roman(n: int) -> str:
    if not 0 < n < 4000:
        raise ToolError("Roman numerals cover 1-3999")
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
            (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out, n = out + s, n - v
    return out


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def calculate(ctx: ToolContext, expression: str) -> str:
        """Evaluate a math expression exactly (e.g. "sqrt(2)*3^4", "15% of" -> use percentage).

        Args:
            expression: Arithmetic with + - * / ^ and functions like sqrt, sin, log.
        """
        result = safe_eval(expression)
        return f"{result:.12g}" if isinstance(result, float) else str(result)

    @reg.tool()
    def unit_convert(ctx: ToolContext, value: float, from_unit: str, to_unit: str) -> str:
        """Convert between units: length, mass, volume, speed, data size, time, temperature
        (c, f, k).

        Args:
            value: Amount.
            from_unit: e.g. "km", "lb", "f", "gb".
            to_unit: e.g. "mi", "kg", "c", "mib".
        """
        return f"{value} {from_unit} = {convert_units(value, from_unit, to_unit):.6g} {to_unit}"

    @reg.tool()
    def percentage(ctx: ToolContext, part: float, whole: float) -> str:
        """Compute what percent ``part`` is of ``whole`` and the percent change between them.

        Args:
            part: The part (or new value).
            whole: The whole (or old value).
        """
        if whole == 0:
            raise ToolError("whole must not be 0")
        return (f"{part} is {part / whole * 100:.4g}% of {whole}\n"
                f"change from {whole} to {part}: {(part - whole) / whole * 100:+.4g}%")

    @reg.tool()
    def stats_summary(ctx: ToolContext, numbers: list[float]) -> str:
        """Descriptive statistics: count, mean, median, mode, stdev, min, max.

        Args:
            numbers: The data.
        """
        if not numbers:
            raise ToolError("Empty list")
        sd = statistics.stdev(numbers) if len(numbers) > 1 else 0.0
        return (f"count {len(numbers)}\nmean {statistics.fmean(numbers):.6g}\n"
                f"median {statistics.median(numbers):.6g}\nmode {statistics.mode(numbers):g}\n"
                f"stdev {sd:.6g}\nmin {min(numbers):g}\nmax {max(numbers):g}")

    @reg.tool()
    def solve_quadratic(ctx: ToolContext, a: float, b: float, c: float) -> str:
        """Solve a·x² + b·x + c = 0 (real and complex roots).

        Args:
            a: Coefficient of x².
            b: Coefficient of x.
            c: Constant.
        """
        if a == 0:
            if b == 0:
                raise ToolError("Not an equation")
            return f"x = {-c / b:g}"
        d = b * b - 4 * a * c
        if d >= 0:
            r = math.sqrt(d)
            return f"x1 = {(-b + r) / (2 * a):g}, x2 = {(-b - r) / (2 * a):g}"
        r = math.sqrt(-d) / (2 * a)
        return f"x = {-b / (2 * a):g} ± {abs(r):g}i"

    @reg.tool()
    def is_prime(ctx: ToolContext, n: int) -> str:
        """Check whether an integer is prime.

        Args:
            n: Integer to test.
        """
        if n < 2:
            return f"{n} is not prime"
        for p in range(2, math.isqrt(n) + 1):
            if n % p == 0:
                return f"{n} is not prime (divisible by {p})"
        return f"{n} is prime"

    @reg.tool()
    def factorize(ctx: ToolContext, n: int) -> str:
        """Prime factorisation of an integer.

        Args:
            n: Integer ≥ 2.
        """
        if n < 2 or n > 10**15:
            raise ToolError("n must be between 2 and 10^15")
        factors, p, m = [], 2, n
        while p * p <= m:
            while m % p == 0:
                factors.append(p)
                m //= p
            p += 1
        if m > 1:
            factors.append(m)
        return f"{n} = " + " × ".join(map(str, factors))

    @reg.tool()
    def gcd_lcm(ctx: ToolContext, numbers: list[int]) -> str:
        """Greatest common divisor and least common multiple.

        Args:
            numbers: Two or more integers.
        """
        return f"gcd {math.gcd(*numbers)}\nlcm {math.lcm(*numbers)}"

    @reg.tool()
    def base_convert(ctx: ToolContext, number: str, from_base: int = 10,
                     to_base: int = 2) -> str:
        """Convert an integer between bases 2-36 (binary, octal, hex...).

        Args:
            number: The number as text, e.g. "ff".
            from_base: Source base.
            to_base: Target base.
        """
        n = int(number, from_base)
        digits = "0123456789abcdefghijklmnopqrstuvwxyz"
        if n == 0:
            return "0"
        out, neg, n = "", n < 0, abs(n)
        while n:
            n, r = divmod(n, to_base)
            out = digits[r] + out
        return ("-" if neg else "") + out

    @reg.tool()
    def roman_numeral(ctx: ToolContext, value: str) -> str:
        """Convert between Arabic and Roman numerals.

        Args:
            value: "2024" or "MMXXIV".
        """
        if value.strip().isdigit():
            return to_roman(int(value))
        romans = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
        s = value.strip().upper()
        total = sum(-romans[a] if romans[a] < romans[b] else romans[a]
                    for a, b in zip(s, s[1:] + "I", strict=True))
        return str(total)

    @reg.tool()
    def random_number(ctx: ToolContext, minimum: int = 1, maximum: int = 100,
                      count: int = 1) -> str:
        """Generate random integers (dice, raffles, decisions).

        Args:
            minimum: Lowest value.
            maximum: Highest value.
            count: How many numbers.
        """
        return ", ".join(str(random.randint(minimum, maximum)) for _ in range(min(count, 100)))

    @reg.tool()
    def compound_interest(ctx: ToolContext, principal: float, annual_rate_percent: float,
                          years: float, times_per_year: int = 12,
                          monthly_contribution: float = 0.0) -> str:
        """Future value of savings with compound interest and optional monthly deposits.

        Args:
            principal: Starting amount.
            annual_rate_percent: Interest rate per year, e.g. 5.
            years: Duration.
            times_per_year: Compounding periods per year.
            monthly_contribution: Extra deposit each month.
        """
        r = annual_rate_percent / 100 / times_per_year
        n = int(times_per_year * years)
        fv = principal * (1 + r) ** n
        if monthly_contribution:
            rm = annual_rate_percent / 100 / 12
            months = int(years * 12)
            fv += monthly_contribution * (((1 + rm) ** months - 1) / rm if rm else months)
        invested = principal + monthly_contribution * years * 12
        return f"future value {fv:,.2f}\ninvested {invested:,.2f}\ngain {fv - invested:,.2f}"

    @reg.tool()
    def loan_payment(ctx: ToolContext, amount: float, annual_rate_percent: float,
                     years: float) -> str:
        """Monthly payment, total paid and total interest of a fixed-rate loan.

        Args:
            amount: Loan amount.
            annual_rate_percent: Interest rate per year.
            years: Term in years.
        """
        n = int(years * 12)
        r = annual_rate_percent / 100 / 12
        pay = amount / n if r == 0 else amount * r / (1 - (1 + r) ** -n)
        return (f"monthly payment {pay:,.2f}\ntotal paid {pay * n:,.2f}\n"
                f"total interest {pay * n - amount:,.2f}")

    @reg.tool()
    def bmi(ctx: ToolContext, weight_kg: float, height_cm: float) -> str:
        """Body-mass index with its WHO category.

        Args:
            weight_kg: Weight in kilograms.
            height_cm: Height in centimetres.
        """
        value = weight_kg / (height_cm / 100) ** 2
        cat = ("underweight" if value < 18.5 else "normal" if value < 25 else
               "overweight" if value < 30 else "obesity")
        return f"BMI {value:.1f} ({cat})"
