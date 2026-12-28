"""Bilah navigasi dan filter yang tetap terpasang di semua halaman."""

import streamlit as st

from src.news_analytics import PERIODS, SEARCH_FIELDS

from . import data, state


def filters(dataset) -> data.Filters:
    session = st.session_state
    st.text_input("Kata kunci", key="news_search", on_change=state.sync_search,
                  placeholder="Cari topik berita...")
    search_fields = list(SEARCH_FIELDS) if dataset is None or dataset.has_text_source else ["Judul"]
    if session.get("search_field") not in search_fields:
        session.search_field = search_fields[0]
    st.selectbox("Cari pada", search_fields, key="search_field")
    custom = st.selectbox("Periode", ["Semua tanggal", "Pilih rentang"],
                          key="date_mode") == "Pilih rentang"
    start = end = None
    if custom and dataset is not None:
        info = data.dataset_info(dataset)
        first, last = info["first_date"], info["last_date"]
        if first and last:
            chosen = st.date_input(
                "Rentang tanggal berita", value=session.get("saved_range", (first, last)),
                min_value=first, max_value=last, format="DD/MM/YYYY", key="date_range",
            )
            if len(chosen) == 2:
                start, end = chosen
                session.saved_range = chosen
            else:
                st.caption("Pilih tanggal awal dan akhir.")
        else:
            st.caption("Tidak ada tanggal publikasi yang valid.")
    if custom:
        st.caption("Rentang tanggal hanya mencakup artikel bertanggal valid.")
    else:
        st.checkbox("Sertakan tanggal tidak valid", key="include_undated",
                    help="Tren selalu memakai tanggal publikasi yang valid.",
                    on_change=state.save_undated)
    st.selectbox("Resolusi tren", list(PERIODS), key="period_grain")
    st.selectbox("Analisis kata dari", ["Judul", "Isi berita"], key="keyword_source")
    st.selectbox("Artikel per halaman", [50, 100, 250, 500], key="row_limit")
    st.button("Reset semua filter", on_click=state.reset_filters, width="stretch")
    return data.Filters(
        search_text=session.news_search.strip(), search_field=session.search_field,
        start_date=start, end_date=end, include_undated=not custom and session.include_undated,
        interval=session.period_grain, keyword_source=session.keyword_source,
        page_size=session.row_limit,
    )


def navbar(dataset) -> data.Filters:
    with st.sidebar:
        st.title("Filter arsip")
        st.caption("Saring artikel pada halaman Ringkasan, Analisis, dan Eksplorasi.")
        active_filters = filters(dataset)
    with st.container(key="orbit_nav", horizontal=True, vertical_alignment="center", gap=None):
        st.button("IndoNews", key="orbit_brand", on_click=state.navigate, args=("Beranda",))
        with st.container(key="orbit_links", horizontal=True, width="content", gap=None):
            for i, page in enumerate(state.PAGES):
                st.button(page, key=f"nav_{i}", on_click=state.navigate, args=(page,),
                          type="primary" if page == st.session_state.page else "secondary")
    return active_filters
