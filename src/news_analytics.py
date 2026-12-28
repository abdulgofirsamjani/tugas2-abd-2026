"""DuckDB and Polars analytics over the raw IndoNews Parquet dataset."""

from __future__ import annotations

import json
from datetime import date, datetime

import duckdb
import polars as pl

from .phase3_adapter import RawDataset, open_raw_dataset
from .queries import FilterArtikel, query_agregasi_temporal
from .utils import frekuensi_kata

KEYWORD_SAMPLE_LIMIT = 10_000
MAX_ROW_LIMIT = 1_000
PERIODS = {
    "Harian": ("day", "1d", 7),
    "Mingguan": ("week", "1w", 4),
    "Bulanan": ("month", "1mo", 3),
    "Tahunan": ("year", "1y", 3),
}
PHASE2_TREND_INTERVALS = {"Harian": "1 DAY", "Bulanan": "1 MONTH", "Tahunan": "1 YEAR"}
PHASE2_SEARCH_FIELDS = {"Judul": "judul", "Isi berita": "isi", "Judul dan isi": "semua"}
SEARCH_FIELDS = {
    "Judul": ("title",),
    "Isi berita": ("text",),
    "Judul dan isi": ("title", "text"),
}


def _to_polars(
    con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None
) -> pl.DataFrame:
    """Convert a DuckDB relation to Polars without DuckDBPyConnection.pl()."""
    relation = con.sql(sql, params=params or [])
    return pl.from_arrow(relation.to_arrow_table())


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


def _where_clause(
    *,
    start_date: date | str | None,
    end_date: date | str | None,
    include_undated: bool,
    search_text: str,
    search_field: str,
    temporal: bool = False,
) -> tuple[str, list]:
    start = _date_value(start_date)
    end = _date_value(end_date)
    if start is not None and end is not None and start > end:
        raise ValueError("Tanggal awal harus sebelum atau sama dengan tanggal akhir.")
    if search_field not in SEARCH_FIELDS:
        raise ValueError("Lokasi pencarian harus judul, isi berita, atau judul dan isi.")

    clauses: list[str] = []
    params: list = []
    if temporal or not include_undated or start is not None or end is not None:
        clauses.append("tanggal IS NOT NULL")
    if start is not None:
        clauses.append("tanggal >= ?")
        params.append(start)
    if end is not None:
        clauses.append("tanggal <= ?")
        params.append(end)

    term = search_text.strip()
    if term:
        matches = [f"CONTAINS(LOWER(COALESCE({column}, '')), LOWER(?))" for column in SEARCH_FIELDS[search_field]]
        clauses.append("(" + " OR ".join(matches) + ")")
        params.extend([term] * len(matches))
    return ("WHERE " + " AND ".join(clauses) if clauses else ""), params


def _validate_limit(limit: int, *, maximum: int = MAX_ROW_LIMIT) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= maximum:
        raise ValueError(f"Batas hasil harus bilangan bulat antara 1 dan {maximum}.")


def get_dataset_info(dataset: RawDataset) -> dict:
    """Return counts and quality indicators computed from raw articles."""
    if dataset.dashboard:
        if dataset.validation_file is None or not dataset.validation_file.is_file():
            raise FileNotFoundError("validation_dashboard.json tidak ditemukan.")
        summary = json.loads(dataset.validation_file.read_text(encoding="utf-8"))
        start = summary["date_range"].get("start")
        end = summary["date_range"].get("end")
        return {
            "total_articles": int(summary["total_rows"]),
            "source_rows": int(summary["total_rows"]),
            "duplicate_rows": None,
            "unique_links": int(summary["unique_urls"]),
            "first_date": date.fromisoformat(start) if start else None,
            "last_date": date.fromisoformat(end) if end else None,
            "invalid_dates": int(summary.get("invalid_dates", 0)),
            "missing_titles": int(summary.get("missing_titles", 0)),
            "missing_bodies": int(summary.get("missing_bodies", 0)),
            "missing_links": int(summary.get("missing_links", 0)),
            "avg_title_chars": summary.get("avg_title_chars"),
            "avg_body_chars": summary.get("avg_body_chars"),
            "columns": list(dataset.columns),
            "file_count": int(summary.get("file_count", 1)),
            "source_bytes": int(summary["file_size_bytes"]),
            "revision": dataset.revision,
        }
    with open_raw_dataset(dataset) as con:
        row = _to_polars(
            con,
            """
            SELECT
                COUNT(*)::BIGINT AS total_articles,
                COUNT(*)::BIGINT AS source_rows,
                COUNT(DISTINCT _source_file)::BIGINT AS source_file_count,
                COUNT(DISTINCT NULLIF(TRIM(link), ''))::BIGINT AS unique_links,
                MIN(tanggal) AS first_date,
                MAX(tanggal) AS last_date,
                COUNT(*) FILTER (WHERE tanggal IS NULL)::BIGINT AS invalid_dates,
                COUNT(*) FILTER (WHERE NULLIF(TRIM(title), '') IS NULL)::BIGINT AS missing_titles,
                COUNT(*) FILTER (WHERE NULLIF(TRIM(text), '') IS NULL)::BIGINT AS missing_bodies,
                COUNT(*) FILTER (WHERE NULLIF(TRIM(link), '') IS NULL)::BIGINT AS missing_links,
                ROUND(AVG(panjang_judul), 1) AS avg_title_chars,
                ROUND(AVG(panjang_isi), 1) AS avg_body_chars
            FROM artikel
            """,
        ).row(0, named=True)

    row["duplicate_rows"] = None
    row["columns"] = list(dataset.columns)
    row["file_count"] = row.pop("source_file_count")
    row["source_bytes"] = (
        None if dataset.remote
        else sum(path.stat().st_size for path in dataset.parquet_files)
    )
    row["revision"] = dataset.revision
    return row


def get_filtered_summary(
    dataset: RawDataset, *, start_date: date | str | None, end_date: date | str | None,
    include_undated: bool, search_text: str, search_field: str,
) -> dict:
    where, params = _where_clause(
        start_date=start_date, end_date=end_date, include_undated=include_undated,
        search_text=search_text, search_field=search_field,
    )
    include_text = bool(search_text.strip() and "text" in SEARCH_FIELDS[search_field])
    with open_raw_dataset(dataset, include_text=include_text) as con:
        return _to_polars(
            con,
            f"""
            SELECT
                COUNT(*)::BIGINT AS total_articles,
                COUNT(DISTINCT NULLIF(TRIM(link), ''))::BIGINT AS unique_links,
                ROUND(AVG(panjang_isi), 1) AS avg_body_chars,
                COUNT(*) FILTER (WHERE tanggal IS NOT NULL)::BIGINT AS dated_articles
            FROM artikel {where}
            """,
            params,
        ).row(0, named=True)


def get_trend(
    dataset: RawDataset, *, interval: str, start_date: date | str | None,
    end_date: date | str | None, include_undated: bool, search_text: str,
    search_field: str,
) -> pl.DataFrame:
    period = PERIODS.get(interval)
    if period is None:
        raise ValueError("Interval tren tidak didukung.")
    unit, every, window = period
    where, params = _where_clause(
        start_date=start_date, end_date=end_date, include_undated=include_undated,
        search_text=search_text, search_field=search_field, temporal=True,
    )
    include_text = bool(search_text.strip() and "text" in SEARCH_FIELDS[search_field])
    with open_raw_dataset(dataset, include_text=include_text) as con:
        if phase2_interval := PHASE2_TREND_INTERVALS.get(interval):
            # View artikel Phase 3 memakai kolom tanggal yang sama dengan kueri Phase 2.
            # Koneksi tetap milik satu pemanggilan, sehingga aman untuk sesi paralel.
            query_filters = FilterArtikel(
                start_date=start_date, end_date=end_date,
                keyword=search_text, search_in=PHASE2_SEARCH_FIELDS[search_field],
                include_invalid_dates=include_undated,
            )
            frame = query_agregasi_temporal(con, phase2_interval, query_filters).rename(
                {"periode_waktu": "period", "volume": "articles"}
            )
        else:
            # Phase 2 belum menyediakan interval minggu; pertahankan semantik UI.
            frame = _to_polars(
                con,
                f"""
                SELECT DATE_TRUNC('{unit}', tanggal)::DATE AS period,
                       COUNT(*)::BIGINT AS articles
                FROM artikel {where}
                GROUP BY 1
                ORDER BY 1
                """,
                params,
            )
    if frame.is_empty():
        return frame.with_columns(pl.lit(None, dtype=pl.Float64).alias("moving_average"))
    frame = frame.upsample("period", every=every).with_columns(pl.col("articles").fill_null(0))
    return frame.with_columns(
        pl.col("articles").rolling_mean(window_size=window).round(1).alias("moving_average")
    )


def get_length_distribution(
    dataset: RawDataset, *, start_date: date | str | None, end_date: date | str | None,
    include_undated: bool, search_text: str, search_field: str,
) -> pl.DataFrame:
    where, params = _where_clause(
        start_date=start_date, end_date=end_date, include_undated=include_undated,
        search_text=search_text, search_field=search_field,
    )
    return _query(
        dataset,
        f"""
        SELECT 'Judul' AS metric,
               LEAST(FLOOR(panjang_judul / 25.0) * 25, 200)::INTEGER AS length_bin,
               COUNT(*)::BIGINT AS articles
        FROM artikel {where} {'AND' if where else 'WHERE'} COALESCE(panjang_judul, 0) > 0
        GROUP BY 1, 2
        UNION ALL
        SELECT 'Isi berita' AS metric,
               LEAST(FLOOR(panjang_isi / 1000.0) * 1000, 20000)::INTEGER AS length_bin,
               COUNT(*)::BIGINT AS articles
        FROM artikel {where} {'AND' if where else 'WHERE'} COALESCE(panjang_isi, 0) > 0
        GROUP BY 1, 2
        ORDER BY metric, length_bin
        """,
        params + params,
        include_text=bool(search_text.strip() and "text" in SEARCH_FIELDS[search_field]),
    )


def get_source_domains(
    dataset: RawDataset, *, start_date: date | str | None, end_date: date | str | None,
    include_undated: bool, search_text: str, search_field: str, limit: int = 12,
) -> pl.DataFrame:
    _validate_limit(limit)
    where, params = _where_clause(
        start_date=start_date, end_date=end_date, include_undated=include_undated,
        search_text=search_text, search_field=search_field,
    )
    return _query(
        dataset,
        f"""
        WITH domains AS (SELECT domain FROM artikel {where})
        SELECT domain, COUNT(*)::BIGINT AS articles
        FROM domains
        WHERE domain IS NOT NULL AND domain <> ''
        GROUP BY domain
        ORDER BY articles DESC, domain
        LIMIT ?
        """,
        [*params, limit],
        include_text=bool(search_text.strip() and "text" in SEARCH_FIELDS[search_field]),
    )


def get_keyword_counts(
    dataset: RawDataset, *, source_field: str, start_date: date | str | None,
    end_date: date | str | None, include_undated: bool, search_text: str,
    search_field: str, limit: int = 20,
) -> pl.DataFrame:
    if source_field not in {"title", "text"}:
        raise ValueError("Kolom kata kunci harus title atau text.")
    _validate_limit(limit, maximum=100)
    if dataset.dashboard:
        if dataset.validation_file is None or not dataset.validation_file.is_file():
            raise FileNotFoundError("validation_dashboard.json tidak ditemukan.")
        summary = json.loads(dataset.validation_file.read_text(encoding="utf-8"))
        values = summary.get("keywords", {}).get(source_field)
        if values is None:
            raise ValueError(
                f"Kata {source_field} belum dipra-hitung dalam validation_dashboard.json."
            )
        return pl.DataFrame(
            values[:limit], schema={"keyword": pl.String, "frequency": pl.Int64}
        )
    where, params = _where_clause(
        start_date=start_date, end_date=end_date, include_undated=include_undated,
        search_text=search_text, search_field=search_field,
    )
    with open_raw_dataset(dataset) as con:
        documents = _to_polars(
            con,
            f"""
            SELECT LEFT({source_field}, 1500) AS content
            FROM artikel {where} {'AND' if where else 'WHERE'} NULLIF(TRIM({source_field}), '') IS NOT NULL
            ORDER BY HASH(COALESCE(link, title, text, '')),
                     COALESCE(link, ''), COALESCE(title, ''), COALESCE(text, '')
            LIMIT ?
            """,
            [*params, KEYWORD_SAMPLE_LIMIT],
        )
    if documents.is_empty():
        return pl.DataFrame(
            {"keyword": [], "frequency": []},
            schema={"keyword": pl.String, "frequency": pl.Int64},
        )
    counts = frekuensi_kata(
        [documents.rename({"content": source_field}).lazy()], source_field, limit
    )
    return counts.rename({"kata": "keyword", "frekuensi": "frequency"})


def get_articles(
    dataset: RawDataset, *, start_date: date | str | None, end_date: date | str | None,
    include_undated: bool, search_text: str, search_field: str, limit: int = 100,
    offset: int = 0,
) -> pl.DataFrame:
    _validate_limit(limit)
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("Offset hasil harus bilangan bulat nol atau lebih.")
    where, params = _where_clause(
        start_date=start_date, end_date=end_date, include_undated=include_undated,
        search_text=search_text, search_field=search_field,
    )
    return _query(
        dataset,
        f"""
        SELECT tanggal AS date, title, link,
               panjang_judul::INTEGER AS title_chars,
               panjang_isi::BIGINT AS body_chars
        FROM artikel {where}
        ORDER BY tanggal DESC NULLS LAST, title, link
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
        include_text=bool(search_text.strip() and "text" in SEARCH_FIELDS[search_field]),
    )


def _query(
    dataset: RawDataset, sql: str, params: list | None = None, *, include_text: bool = False
) -> pl.DataFrame:
    with open_raw_dataset(dataset, include_text=include_text) as con:
        return _to_polars(con, sql, params)
