"""Kueri analitik DuckDB untuk view artikel dari src.pipeline.koneksi_dataset."""

from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date, datetime

import duckdb
import polars as pl

from .utils import (
    deteksi_anomali_iqr_polars as deteksi_anomali_iqr_polars,
    frekuensi_kata,
    hitung_moving_average_polars as hitung_moving_average_polars,
)


FIELDS = {"judul": "title", "isi": "text"}
PERIODS = {"1 DAY": "day", "1 MONTH": "month", "1 YEAR": "year"}
ARTICLE_COLS = "tanggal, date AS tanggal_asli, title, link, panjang_judul, panjang_isi"
ARTICLE_SORT = {
    "terbaru": "tanggal DESC NULLS LAST",
    "terlama": "tanggal ASC NULLS LAST",
    "judul_terpanjang": "panjang_judul DESC NULLS LAST, tanggal DESC NULLS LAST",
    "isi_terpanjang": "panjang_isi DESC NULLS LAST, tanggal DESC NULLS LAST",
}
VALID_LINK = "link IS NOT NULL AND trim(link) <> ''"


@dataclass(frozen=True)
class FilterArtikel:
    """Filter yang dapat dibagikan antara kueri, transformasi, dan cache."""

    start_date: date | str | None = None
    end_date: date | str | None = None
    year: int | None = None
    month: int | None = None
    keyword: str = ""
    search_in: str = "semua"
    include_invalid_dates: bool = True


def _date_value(value: date | str | None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str):
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("Tanggal harus memakai format YYYY-MM-DD.")


def _where(filters: FilterArtikel, *, temporal: bool = False) -> tuple[str, list]:
    start = _date_value(filters.start_date)
    end = _date_value(filters.end_date)
    if start is not None and end is not None and start > end:
        raise ValueError("Tanggal awal harus sebelum atau sama dengan tanggal akhir.")
    if filters.search_in not in (*FIELDS, "semua"):
        raise ValueError("Lokasi pencarian harus semua, judul, atau isi.")
    if filters.year is not None and not 1 <= filters.year <= 9999:
        raise ValueError("Tahun harus berada pada rentang 1–9999.")
    if filters.month is not None and not 1 <= filters.month <= 12:
        raise ValueError("Bulan harus berada pada rentang 1–12.")

    clauses, params = [], []
    if temporal or not filters.include_invalid_dates:
        clauses.append("tanggal IS NOT NULL")
    if filters.year is not None:
        first_month = filters.month or 1
        last_month = filters.month or 12
        first_day = date(filters.year, first_month, 1)
        last_day = date(filters.year, last_month, monthrange(filters.year, last_month)[1])
        clauses.append("tanggal BETWEEN ? AND ?")
        params.extend([first_day, last_day])
    elif filters.month is not None:
        clauses.append("month(tanggal) = ?")
        params.append(filters.month)
    if start is not None:
        clauses.append("tanggal >= ?")
        params.append(start)
    if end is not None:
        clauses.append("tanggal <= ?")
        params.append(end)

    keyword = filters.keyword.strip()
    if keyword:
        columns = FIELDS.values() if filters.search_in == "semua" else [FIELDS[filters.search_in]]
        matches = [f"contains(lower({column}), lower(?))" for column in columns]
        clauses.append("(" + " OR ".join(matches) + ")")
        params.extend([keyword] * len(matches))
    return " AND ".join(clauses) if clauses else "TRUE", params


def _execute_to_polars(con: duckdb.DuckDBPyConnection, sql: str, params: list) -> pl.DataFrame:
    return con.execute(sql, params).pl()


def _validate_limit(n: int) -> None:
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 1000:
        raise ValueError("Jumlah hasil harus bilangan bulat antara 1 dan 1000.")


def query_ringkasan_dataset(
    con: duckdb.DuckDBPyConnection, filters: FilterArtikel = FilterArtikel()
) -> pl.DataFrame:
    """Hitung KPI dan tanggal minimum/maksimum dari artikel terfilter."""
    where, params = _where(filters)
    summary = _execute_to_polars(con, f"""
        SELECT COUNT(*) AS total_artikel,
               COUNT(DISTINCT link) FILTER (WHERE {VALID_LINK}) AS url_unik,
               ROUND(AVG(panjang_judul), 2) AS rata_panjang_judul,
               ROUND(AVG(panjang_isi), 2) AS rata_panjang_artikel,
               COUNT(tanggal) AS tanggal_valid,
               COUNT(*) FILTER (WHERE tanggal IS NULL) AS tanggal_tidak_valid,
               MIN(tanggal) AS tanggal_minimum,
               MAX(tanggal) AS tanggal_maksimum
        FROM artikel WHERE {where}
    """, params)
    peak = query_agregasi_temporal(con, filters=filters).sort(
        ["volume", "periode_waktu"], descending=[True, False]
    )
    peak_date, peak_volume = peak.row(0) if peak.height else (None, 0)
    return summary.with_columns(
        pl.lit(peak_date, dtype=pl.Date).alias("tanggal_puncak"),
        pl.lit(peak_volume, dtype=pl.Int64).alias("volume_puncak"),
    )


def query_ringkasan_wilayah(
    con: duckdb.DuckDBPyConnection, table_name: str = "artikel"
) -> pl.DataFrame:
    """Alias kompatibilitas nama lama untuk ringkasan dataset berita."""
    if table_name not in {"artikel", "transaksi"}:
        raise ValueError("Gunakan koneksi dari koneksi_dataset dengan view artikel.")
    return query_ringkasan_dataset(con)


def query_distribusi_kategori(
    con: duckdb.DuckDBPyConnection, table_name: str = "artikel"
) -> pl.DataFrame:
    """Pertahankan nama fungsi template untuk menandai fitur yang tidak didukung."""
    raise NotImplementedError("Indonesian News AZ tidak memiliki kolom kategori.")


def query_agregasi_temporal(
    con: duckdb.DuckDBPyConnection,
    interval: str = "1 DAY",
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    """Jumlah artikel per hari, bulan, atau tahun dari tanggal publikasi valid."""
    period = PERIODS.get(interval.strip().upper())
    if period is None:
        raise ValueError("Interval harus 1 DAY, 1 MONTH, atau 1 YEAR.")
    where, params = _where(filters, temporal=True)
    return _execute_to_polars(con, f"""
        SELECT date_trunc(?, tanggal)::DATE AS periode_waktu, COUNT(*) AS volume
        FROM artikel WHERE {where}
        GROUP BY 1 ORDER BY 1
    """, [period, *params])


def query_top_n(
    con: duckdb.DuckDBPyConnection,
    n: int = 10,
    *,
    order_by: str = "terbaru",
    filters: FilterArtikel = FilterArtikel(),
    include_text: bool = False,
) -> pl.DataFrame:
    """Ambil artikel teratas dengan batas dan urutan yang konsisten."""
    _validate_limit(n)
    order = ARTICLE_SORT.get(order_by)
    if order is None:
        raise ValueError("Urutan harus terbaru, terlama, judul_terpanjang, atau isi_terpanjang.")
    where, params = _where(filters)
    extra = ", text" if include_text else ""
    return _execute_to_polars(con, f"""
        SELECT {ARTICLE_COLS}{extra}
        FROM artikel WHERE {where}
        ORDER BY {order}, link, title, date, panjang_judul, panjang_isi{extra}
        LIMIT ?
    """, [*params, n])


def query_pencarian_artikel(
    con: duckdb.DuckDBPyConnection,
    keyword: str,
    search_in: str = "semua",
    *,
    n: int = 100,
    filters: FilterArtikel = FilterArtikel(),
    include_text: bool = False,
) -> pl.DataFrame:
    """Cari substring literal tanpa membedakan huruf besar dan kecil.

    Mendelegasikan eksekusi ke `query_top_n` (batas 1..1000 baris, urutan default `terbaru`).
    """
    return query_top_n(
        con, n, filters=replace(filters, keyword=keyword, search_in=search_in),
        include_text=include_text,
    )


def query_distribusi_panjang_artikel(
    con: duckdb.DuckDBPyConnection,
    kolom: str = "isi",
    lebar_bin: int = 1,
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    """Hitung distribusi panjang karakter dengan batas bin inklusif."""
    lengths = {"judul": "panjang_judul", "isi": "panjang_isi"}
    if kolom not in lengths:
        raise ValueError("Kolom panjang harus judul atau isi.")
    if not isinstance(lebar_bin, int) or isinstance(lebar_bin, bool) or not 1 <= lebar_bin <= 1_000_000:
        raise ValueError("Lebar bin harus bilangan bulat antara 1 dan 1.000.000.")
    length = lengths[kolom]
    where, params = _where(filters)
    return _execute_to_polars(con, f"""
        WITH bins AS (
            SELECT ({length} // ?) * ? AS batas_bawah
            FROM artikel WHERE {where} AND {length} IS NOT NULL
        )
        SELECT batas_bawah, batas_bawah + ? - 1 AS batas_atas, COUNT(*) AS jumlah_artikel
        FROM bins GROUP BY 1 ORDER BY 1
    """, [lebar_bin, lebar_bin, *params, lebar_bin])


def query_url_unik(
    con: duckdb.DuckDBPyConnection, filters: FilterArtikel = FilterArtikel()
) -> pl.DataFrame:
    """Hitung URL berbeda dengan mengabaikan URL kosong."""
    where, params = _where(filters)
    return _execute_to_polars(con, f"""
        SELECT COUNT(DISTINCT link) AS url_unik
        FROM artikel WHERE {where} AND {VALID_LINK}
    """, params)


def query_perbandingan_periode(
    con: duckdb.DuckDBPyConnection,
    awal_a: date | str,
    akhir_a: date | str,
    awal_b: date | str,
    akhir_b: date | str,
    *,
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    """Bandingkan dua rentang inklusif, dengan periode A sebagai dasar."""
    a_start, a_end, b_start, b_end = map(_date_value, (awal_a, akhir_a, awal_b, akhir_b))
    if None in (a_start, a_end, b_start, b_end) or a_start > a_end or b_start > b_end:
        raise ValueError("Kedua periode membutuhkan tanggal awal dan akhir yang berurutan.")
    min_date, max_date = min(a_start, b_start), max(a_end, b_end)
    where, params = _where(filters, temporal=True)
    return _execute_to_polars(con, f"""
        WITH counts AS (
            SELECT COUNT(*) FILTER (WHERE tanggal BETWEEN ? AND ?) AS jumlah_a,
                   COUNT(*) FILTER (WHERE tanggal BETWEEN ? AND ?) AS jumlah_b
            FROM artikel
            WHERE {where} AND tanggal BETWEEN ? AND ?
        )
        SELECT jumlah_a, jumlah_b, jumlah_b - jumlah_a AS selisih,
               ROUND((jumlah_b - jumlah_a) * 100.0 / NULLIF(jumlah_a, 0), 2) AS perubahan_persen
        FROM counts
    """, [a_start, a_end, b_start, b_end, *params, min_date, max_date])


def query_filter_tanggal(
    con: duckdb.DuckDBPyConnection,
    start_date: date | str | None = None,
    end_date: date | str | None = None,
    *,
    n: int = 100,
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    """Tampilkan artikel pada rentang tanggal inklusif tanpa tanggal tidak valid.

    Mendelegasikan eksekusi ke `query_top_n` (batas 1..1000 baris, urutan default `terbaru`).
    """
    return query_top_n(con, n, filters=replace(
        filters,
        start_date=start_date if start_date is not None else filters.start_date,
        end_date=end_date if end_date is not None else filters.end_date,
        include_invalid_dates=False,
    ))


def query_frekuensi_kata(
    con: duckdb.DuckDBPyConnection,
    kolom: str = "judul",
    n: int = 30,
    filters: FilterArtikel = FilterArtikel(),
) -> pl.DataFrame:
    """Alirkan hanya kolom teks yang dipilih ke transformasi Polars."""
    _validate_limit(n)
    if kolom not in FIELDS:
        raise ValueError("Kolom frekuensi harus judul atau isi.")
    column = FIELDS[kolom]
    where, params = _where(filters)
    with con.execute(
        f"SELECT {column} FROM artikel WHERE {where} AND {column} IS NOT NULL", params
    ).to_arrow_reader(batch_size=1024) as batches:
        return frekuensi_kata((pl.from_arrow(batch).lazy() for batch in batches), column, n)
