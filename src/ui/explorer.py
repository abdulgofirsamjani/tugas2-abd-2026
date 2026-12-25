"""Arsip artikel dengan pencarian bersama, halaman, tautan, dan unduhan."""

import streamlit as st

from . import data, state
from .formatting import number, scope


def pagination(total: int, limit: int) -> int:
    session = st.session_state
    pages = max(1, (total + limit - 1) // limit)
    current = min(max(1, session.article_page), pages)
    session.article_page = current
    session.explorer_page = current
    prev, field, nxt, detail = st.columns([2, 2, 2, 5], vertical_alignment="center")
    with prev:
        st.button("← Sebelumnya", on_click=state.set_page_number, args=(current-1,),
                  disabled=current == 1, width="stretch", key="explorer_previous")
    with field:
        st.number_input("Halaman", min_value=1, max_value=pages, step=1, format="%d",
                        key="explorer_page", label_visibility="collapsed",
                        on_change=state.update_page_number)
    with nxt:
        st.button("Berikutnya →", on_click=state.set_page_number, args=(current+1,),
                  disabled=current == pages, width="stretch", key="explorer_next")
    offset = (current - 1) * limit
    with detail:
        st.caption(f"Halaman {number(current)} dari {number(pages)} · "
                   f"{number(offset+1)}–{number(min(total, offset+limit))} dari {number(total)} artikel")
    return offset


def render(dataset, filters) -> None:
    st.title("Cari di arsip")
    st.session_state.setdefault("archive_search", filters.search_text)
    st.text_input("Cari di arsip", placeholder="Cari topik berita...", key="archive_search",
                  label_visibility="collapsed", on_change=state.search_from,
                  args=("archive_search", "Eksplorasi"))
    st.caption(f"{scope(filters, archive=True)} · Terbaru dahulu")
    with st.spinner("Menghitung hasil pencarian…"):
        total = filters.totals(dataset)["total_articles"]
    if not total:
        st.info("Tidak ada artikel yang cocok. Coba kata kunci lain atau perluas rentang tanggal.")
        return
    offset = pagination(total, filters.page_size)
    with st.spinner("Membaca halaman artikel…"):
        frame = data.articles(dataset, limit=filters.page_size, offset=offset, **filters.query)
    st.dataframe(
        frame, width="stretch", hide_index=True, height=min(520, 38+35*frame.height),
        column_order=["date", "title", "link", "title_chars", "body_chars"],
        column_config={
            "date": st.column_config.DateColumn("Tanggal", format="DD/MM/YYYY", width=115),
            "title": st.column_config.TextColumn("Judul artikel", width="large"),
            "link": st.column_config.LinkColumn("Sumber berita", display_text="Buka berita ↗", width=136),
            "title_chars": st.column_config.NumberColumn("Karakter judul", format="%d", width=130),
            "body_chars": st.column_config.NumberColumn("Karakter isi", format="%d", width=120),
        },
    )
    st.download_button(
        "Unduh halaman ini sebagai CSV", data=frame.write_csv().encode("utf-8-sig"),
        file_name=f"indonews_artikel_halaman_{st.session_state.article_page}.csv",
        mime="text/csv", on_click="ignore",
    )
