"""Number and date formatting shared by the calculator and the website."""

from __future__ import annotations

from datetime import date


def format_number(value: float, digits: int = 2) -> str:
    """Format a number for display, dropping unnecessary trailing zeros."""
    quantized = round(float(value), digits)
    if quantized == int(quantized):
        return f"{int(quantized):,}"
    text = f"{quantized:,.{digits}f}".rstrip("0").rstrip(".")
    return text


def format_rate(value: float) -> str:
    """Format a cost-per-GB figure with extra precision below 1."""
    digits = 2 if abs(value) >= 1 else 4
    return format_number(value, digits)


def format_days(value: float) -> str:
    shown = format_number(value, 1)
    unit = "day" if shown == "1" else "days"
    return f"{shown} {unit}"


def format_date(iso_date: str) -> str:
    value = date.fromisoformat(iso_date)
    return f"{value.day} {value.strftime('%b %Y')}"
