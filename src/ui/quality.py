"""Kelengkapan, skema, dan status sumber untuk seluruh arsip."""

import streamlit as st

from . import data
from .formatting import dots, number, period, size, source_kind


def render(dataset, filters) -> None:
    st.title("Kualitas Data")
    with st.spinner("Memeriksa seluruh arsip…"):
        info = data.dataset_info(dataset)
    total = info["total_articles"]
    kind = source_kind(dataset)
    source_status = {
        "Raw dataset": "Raw dataset (Dataset mentah) dibaca langsung dari Parquet.",
        "Processed dataset": "Processed dataset hasil deduplikasi aktif.",
        "Dashboard snapshot": "Dashboard snapshot ringan hasil deduplikasi aktif.",
    }[kind]
    st.success(f"Sumber data aktif · {source_status}")
    metrics = st.columns(4, gap="medium")
    values = (
        (total, "baris mentah tanpa deduplikasi" if kind == "Raw dataset" else "artikel setelah deduplikasi"),
        (info["unique_links"], "URL unik"),
        (info["file_count"], "file Parquet"),
        (size(info["source_bytes"]), "total ukuran sumber"),
    )
    for column, (value, label) in zip(metrics, values):
        with column:
            st.metric(label, number(value) if isinstance(value, int) else value)
    with st.container(key="schema"):
        st.subheader("Skema")
        st.text(" · ".join(info["columns"]))
        st.caption(f"Tanggal publikasi valid · {period(info['first_date'])} – {period(info['last_date'])}")
        st.caption(f"Revisi sumber · {info['revision']}")
        st.text(dataset.source)
    st.subheader("Kelengkapan data")
    st.caption("Pemeriksaan mencakup seluruh arsip, terlepas dari filter berita.")
    if dataset.dashboard:
        st.caption("Snapshot tidak menyimpan kolom text; kelengkapan isi berasal dari metadata validasi saat snapshot dibuat.")
    checks = [
        ("Tanggal publikasi valid", "Tanggal tidak terbaca", info["invalid_dates"]),
        ("Judul tersedia", "Judul kosong", info["missing_titles"]),
        ("Isi berita tersedia", "Isi berita kosong", info["missing_bodies"]),
        ("URL tersedia", "URL kosong", info["missing_links"]),
    ]
    indicators, table = st.columns([7, 5], gap="medium")
    with indicators:
        if total:
            for label, _, missing in checks:
                ratio = (total-missing) / total
                pct = f"{ratio:.2%}".replace(".", ",")
                st.progress(ratio, text=f"{label} · {pct}")
        else:
            st.caption("Arsip tidak berisi artikel.")
    with table:
        st.dataframe([{"Pemeriksaan": label, "Baris": missing} for _, label, missing in checks],
                     hide_index=True, width="stretch")
    st.caption("Artikel tanpa tanggal valid dapat disertakan dalam pencarian, tetapi dikecualikan dari tren.")
    st.subheader(f"{number(info['file_count'])} file Parquet")
    st.html(dots(info["file_count"]))
