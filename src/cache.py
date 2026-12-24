"""Cache hasil kecil untuk Streamlit. Backend kueri dapat diimpor tanpa Streamlit."""

from datetime import date

import polars as pl
import streamlit as st

from .pipeline import DatasetSnapshot, koneksi_dataset
from .queries import (
    FilterArtikel,
    query_agregasi_temporal,
    query_distribusi_panjang_artikel,
    query_frekuensi_kata,
    query_perbandingan_periode,
    query_ringkasan_dataset,
    query_top_n,
)
from .utils import hitung_moving_average_polars


@st.cache_data(ttl=3600, max_entries=32, show_spinner=False)
def cached_ringkasan_dataset(snapshot: DatasetSnapshot, filters: FilterArtikel = FilterArtikel()) -> pl.DataFrame:
    with koneksi_dataset(snapshot) as con:
        return query_ringkasan_dataset(con, filters)


@st.cache_data(ttl=3600, max_entries=32, show_spinner=False)
def cached_tren_artikel(
    snapshot: DatasetSnapshot,
    interval: str = "1 DAY",
    filters: FilterArtikel = FilterArtikel(),
    window_size: int = 7,
) -> pl.DataFrame:
    interval = interval.strip().upper()
    with koneksi_dataset(snapshot) as con:
        trend = query_agregasi_temporal(con, interval, filters)
    if filters.month is None or filters.year is not None or interval == "1 YEAR" or trend.is_empty():
        return hitung_moving_average_polars(trend, window_size=window_size, interval=interval)

    # A month selected across years contains a separate calendar window in each year.
    yearly = trend.with_columns(pl.col("periode_waktu").dt.year().alias("tahun"))
    return pl.concat(
        hitung_moving_average_polars(period, window_size=window_size, interval=interval)
        for period in yearly.partition_by("tahun", include_key=False)
    ).sort("periode_waktu")


@st.cache_data(ttl=3600, max_entries=32, show_spinner=False)
def cached_top_n(
    snapshot: DatasetSnapshot,
    n: int = 100,
    *,
    order_by: str = "terbaru",
    filters: FilterArtikel = FilterArtikel(),
    include_text: bool = False,
) -> pl.DataFrame:
    with koneksi_dataset(snapshot) as con:
        return query_top_n(con, n, order_by=order_by, filters=filters, include_text=include_text)


@st.cache_data(ttl=3600, max_entries=32, show_spinner=False)
def cached_distribusi_panjang_artikel(
    snapshot: DatasetSnapshot,
    kolom: str = "isi",
    lebar_bin: int = 1,
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    with koneksi_dataset(snapshot) as con:
        return query_distribusi_panjang_artikel(con, kolom, lebar_bin, filters)


@st.cache_data(ttl=3600, max_entries=32, show_spinner=False)
def cached_frekuensi_kata(
    snapshot: DatasetSnapshot,
    kolom: str = "judul",
    n: int = 30,
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    with koneksi_dataset(snapshot) as con:
        return query_frekuensi_kata(con, kolom, n, filters)


@st.cache_data(ttl=3600, max_entries=32, show_spinner=False)
def cached_perbandingan_periode(
    snapshot: DatasetSnapshot,
    awal_a: date | str,
    akhir_a: date | str,
    awal_b: date | str,
    akhir_b: date | str,
    *,
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    with koneksi_dataset(snapshot) as con:
        return query_perbandingan_periode(con, awal_a, akhir_a, awal_b, akhir_b, filters=filters)
