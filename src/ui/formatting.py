"""Format angka dan tanggal pada halaman berbahasa Indonesia."""

import re
from datetime import date
from html import escape

import streamlit as st

MONTHS = ("Januari", "Februari", "Maret", "April", "Mei", "Juni",
          "Juli", "Agustus", "September", "Oktober", "November", "Desember")


def number(value) -> str:
    return "—" if value is None else f"{value:,.0f}".replace(",", ".")


def size(value: int | None) -> str:
    if value is None:
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.2f} {unit}".replace(".", ",")
        value /= 1024


def period(day: date | None, interval: str = "Harian") -> str:
    if day is None:
        return "—"
    if interval == "Tahunan":
        return str(day.year)
    month = f"{MONTHS[day.month - 1]} {day.year}"
    if interval == "Bulanan":
        return month
    prefix = "pekan mulai " if interval == "Mingguan" else ""
    return f"{prefix}{day.day} {month}"


def scope(filters, *, archive=False) -> str:
    parts = []
    if archive:
        parts.append(f"Pencarian pada {filters.search_field.lower()}")
    elif filters.search_text:
        term = re.sub(r"([\\`*_{}\[\]<>()!|~$])", r"\\\1", filters.search_text)
        parts.append(f"“{term}” pada {filters.search_field.lower()}")
    if filters.start_date:
        parts.append(f"{period(filters.start_date)} – {period(filters.end_date)}")
    elif not filters.include_undated:
        parts.append("Hanya tanggal valid")
    else:
        parts.append("Semua tanggal")
    return " · ".join(parts)


def stat(value, label: str) -> None:
    display = escape(value) if isinstance(value, str) else number(value)
    st.html(f'<div class="stat"><strong>{display}</strong>{escape(label)}</div>')


def source_kind(dataset) -> str:
    if dataset.dashboard:
        return "Dashboard snapshot"
    if {"tanggal", "panjang_isi", "salinan"}.issubset(dataset.columns):
        return "Processed dataset"
    return "Raw dataset"


def dots(count: int) -> str:
    return '<div class="file-dots" aria-hidden="true">' + "<i></i>" * count + "</div>"
