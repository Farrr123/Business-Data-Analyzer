"""Security helpers for preventing Excel Formula Injection in exported cells."""

from typing import Any

DANGEROUS_EXCEL_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_excel_value(value: Any) -> Any:
    """
    Neutralize Excel Formula Injection in untrusted string values.

    If ``value`` is a string whose raw or left-stripped text starts with
    ``=``, ``+``, ``-``, ``@``, ``\\t``, or ``\\r``, prefix it with a single
    quote (``'``) so spreadsheet viewers treat it strictly as literal text.

    Numeric values, booleans, ``None``, and non-string objects are returned
    unchanged.
    """
    if not isinstance(value, str) or not value:
        return value

    if value.startswith(DANGEROUS_EXCEL_PREFIXES) or value.lstrip().startswith(
        DANGEROUS_EXCEL_PREFIXES
    ):
        return f"'{value}"

    return value
