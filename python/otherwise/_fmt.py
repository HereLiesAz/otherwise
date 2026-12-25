"""Number and line helpers that reproduce Kotlin/JVM and JavaScript text conventions."""
from __future__ import annotations

import math
import re
from decimal import Decimal
from typing import List, Tuple

_LINE_BREAK = re.compile(r"\r\n|\n|\r")


def kotlin_lines(text: str) -> List[str]:
    """Split like Kotlin ``String.lines()`` (\\n, \\r\\n and \\r; keeps a trailing empty line)."""
    return _LINE_BREAK.split(text)


def is_blank(text: str) -> bool:
    """Kotlin ``isBlank``: empty or whitespace only."""
    return not text.strip()


def _digits(x: float) -> Tuple[str, int]:
    """Shortest round-trip decimal digits of finite non-zero ``abs(x)`` and the point position n (value = 0.DIGITS * 10**n)."""
    _, digits, exp = Decimal(repr(abs(x))).as_tuple()
    full = "".join(map(str, digits))
    text = full.rstrip("0") or "0"
    return text, len(text) + exp + (len(full) - len(text))


def js_number(x: float) -> str:
    """Format a float as JavaScript ``Number.prototype.toString`` (what Kotlin/JS prints for a Double)."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "0"
    d, n = _digits(x)
    k = len(d)
    sign = "-" if x < 0 else ""
    if k <= n <= 21:
        body = d + "0" * (n - k)
    elif 0 < n <= 21:
        body = d[:n] + "." + d[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + d
    else:
        e = n - 1
        body = d[0] + ("." + d[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + body


def kotlin_double(x: float) -> str:
    """Format a float as Kotlin/JVM ``Double.toString`` ("1.0", "0.4", "1.0E10")."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "-0.0" if math.copysign(1.0, x) < 0 else "0.0"
    d, n = _digits(x)
    sign = "-" if x < 0 else ""
    if 1e-3 <= abs(x) < 1e7:
        whole = d[:n].ljust(n, "0") if n > 0 else "0"
        frac = (("0" * -n if n < 0 else "") + d[max(n, 0):]) or "0"
        return f"{sign}{whole}.{frac}"
    return f"{sign}{d[0]}.{d[1:] or '0'}E{n - 1}"


def u16(value: str) -> bytes:
    """Sort key giving Kotlin/JS string order (UTF-16 code units, not code points)."""
    return value.encode("utf-16-be", "surrogatepass")
