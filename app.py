"""IndoNews Orbit — titik masuk dan router Streamlit."""

import duckdb
import streamlit as st

from src.phase3_adapter import resolve_raw_dataset
from src.ui import (
    analytics,
    explorer,
    home,
    navigation,
    overview,
    quality,
    state,
    theme,
)

st.set_page_config(page_title="IndoNews Analytics", layout="wide", initial_sidebar_state="auto")
ROUTES = {
    "Beranda": home.render,
    "Ringkasan": overview.render,
    "Analisis": analytics.render,
    "Eksplorasi": explorer.render,
    "Kualitas Data": quality.render,
}


def main() -> None:
    state.initialize()
    theme.apply()
    try:
        dataset = resolve_raw_dataset()
    except (OSError, ValueError) as exc:
        navigation.navbar(None)
        st.error("Arsip berita tidak tersedia. Periksa berkas Parquet di data/raw/.")
        st.caption("Periksa snapshot lokal di data/processed/, sumber Parquet di data/raw/, atau konfigurasi INDONEWS_DATA_SOURCE.")
        st.text(str(exc))
        return

    state.select_source(dataset.revision)
    page = st.session_state.page
    try:
        filters = navigation.navbar(dataset)
        state.track_filters(filters)
        incomplete = st.session_state.date_mode == "Pilih rentang" and not filters.start_date
        if incomplete and page not in ("Beranda", "Kualitas Data"):
            st.info("Lengkapi tanggal awal dan akhir di Filter untuk melihat artikel.")
            return
        with st.container(key="orbit_home" if page == "Beranda" else "orbit_page"):
            ROUTES[page](dataset, filters)
    except (duckdb.Error, OSError, ValueError) as exc:
        st.error("Data tidak dapat dibaca. Periksa sumber dan filter berita.")
        st.text(str(exc))


main()
