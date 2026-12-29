"""Konsistensi kueri Phase 2 pada view berita Phase 3 dan cache hasil."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import date
from unittest.mock import patch

import polars as pl
import pytest

from src.news_analytics import get_trend
from src.phase3_adapter import RawDataset, open_raw_dataset, resolve_raw_dataset
from src.queries import query_agregasi_temporal
from src.ui import data


@pytest.fixture
def news_sources(tmp_path):
    rows = [
        ("2023-08-01", "https://example.id/1", "Ekonomi awal", "isi ekonomi"),
        ("2023-08-02", "https://example.id/2", "Olahraga", "isi olahraga"),
        ("2023-08-02", "https://example.id/3", "Ekonomi baru", "isi berita"),
        ("2023-09-01", "https://example.id/4", "Ekonomi lanjut", "isi berita"),
        ("2024-01-01", "https://example.id/5", "Ekonomi 2024", "isi berita"),
        ("NaT", "https://example.id/6", "Ekonomi tanpa tanggal", "isi berita"),
    ]
    frame = pl.DataFrame(rows, schema=["date", "link", "title", "text"], orient="row")
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    frame.write_parquet(raw_dir / "news.parquet")
    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    frame.with_columns(
        pl.col("date").str.to_date(strict=False).alias("tanggal"),
        pl.col("title").str.len_chars().alias("panjang_judul"),
        pl.col("text").str.len_chars().alias("panjang_isi"),
        pl.lit(1).alias("salinan"),
    ).write_parquet(processed_dir / "indonesian_news_processed.parquet")
    snapshot_dir = tmp_path / "snapshot"
    snapshot_dir.mkdir()
    snapshot_file = snapshot_dir / "indonesian_news_dashboard.parquet"
    light = frame.select(
        "date", "link", "title",
        pl.col("title").str.len_chars().alias("title_chars"),
        pl.col("text").str.len_chars().alias("body_chars"),
        pl.lit("example.id").alias("domain"),
    )
    light.write_parquet(snapshot_file)
    snapshot = RawDataset(
        directory=snapshot_dir, parquet_files=(snapshot_file,), revision="fixture-snapshot",
        columns=tuple(light.columns), source=str(snapshot_file), dashboard=True,
        text_source=str(processed_dir / "indonesian_news_processed.parquet"),
    )
    return resolve_raw_dataset(raw_dir), resolve_raw_dataset(processed_dir), snapshot


def trend_kwargs(**changes):
    values = {
        "interval": "Bulanan", "start_date": date(2023, 8, 1),
        "end_date": date(2023, 9, 30), "include_undated": True,
        "search_text": "Ekonomi", "search_field": "Judul",
    }
    return values | changes


@pytest.mark.parametrize("index", [0, 1, 2])
@pytest.mark.parametrize("interval,unit", [
    ("Harian", "day"), ("Mingguan", "week"),
    ("Bulanan", "month"), ("Tahunan", "year"),
])
def test_trend_matches_previous_sql_for_each_source(news_sources, index, interval, unit):
    source = news_sources[index]
    kwargs = trend_kwargs(interval=interval)
    actual = get_trend(source, **kwargs).filter(pl.col("articles") > 0)
    with open_raw_dataset(source) as con:
        legacy = con.execute(
            f"""
            SELECT date_trunc('{unit}', tanggal)::DATE AS period,
                   COUNT(*)::BIGINT AS articles
            FROM artikel
            WHERE tanggal IS NOT NULL AND tanggal >= ? AND tanggal <= ?
              AND CONTAINS(LOWER(COALESCE(title, '')), LOWER(?))
            GROUP BY 1 ORDER BY 1
            """,
            [kwargs["start_date"], kwargs["end_date"], kwargs["search_text"]],
        ).pl()
    assert actual.select("period", "articles").to_dicts() == legacy.to_dicts()
    assert actual["articles"].sum() == 3


def test_phase2_query_is_used_only_for_supported_intervals(news_sources):
    with patch("src.news_analytics.query_agregasi_temporal",
               wraps=query_agregasi_temporal) as shared_query:
        for interval in ("Harian", "Bulanan", "Tahunan"):
            assert get_trend(news_sources[0], **trend_kwargs(interval=interval)).height
        assert shared_query.call_count == 3
        assert get_trend(news_sources[0], **trend_kwargs(interval="Mingguan")).height
        assert shared_query.call_count == 3


def test_snapshot_full_text_search_uses_processed_source(news_sources):
    snapshot = news_sources[2]
    with patch("src.news_analytics.query_agregasi_temporal",
               wraps=query_agregasi_temporal) as shared_query:
        result = get_trend(snapshot, **trend_kwargs(search_text="olahraga",
                                                    search_field="Isi berita"))
    assert result["articles"].sum() == 1
    assert shared_query.call_count == 1


def test_cache_keys_include_filters_and_revision(news_sources):
    source = news_sources[0]
    data.trend.clear()
    try:
        with patch("src.news_analytics.query_agregasi_temporal",
                   wraps=query_agregasi_temporal) as shared_query:
            first = data.trend(source, **trend_kwargs())
            again = data.trend(source, **trend_kwargs())
            assert first.equals(again)
            assert first is not again
            assert shared_query.call_count == 1
            data.trend(source, **trend_kwargs(search_text="Olahraga"))
            assert shared_query.call_count == 2
            data.trend(replace(source, revision="new-revision"), **trend_kwargs())
            assert shared_query.call_count == 3
    finally:
        data.trend.clear()


def test_independent_connections_support_concurrent_queries(news_sources):
    requests = [news_sources[i % 3] for i in range(12)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        totals = list(pool.map(
            lambda source: get_trend(source, **trend_kwargs())["articles"].sum(),
            requests,
        ))
    assert totals == [3] * len(requests)


def test_hf_dataset_uses_same_normalized_query_contract(news_sources):
    snapshot = news_sources[2]
    remote = replace(snapshot, directory=None, parquet_files=(),
                     source="hf://datasets/example/news/indonesian_news_dashboard.parquet",
                     revision="hf-fixture")
    assert remote.remote
    original_open = open_raw_dataset

    @contextmanager
    def local_transport(dataset, *, include_text=False):
        assert dataset.remote
        with original_open(snapshot, include_text=include_text) as connection:
            yield connection

    # Emulasi transport HF saja; view dan kueri yang digunakan tetap asli.
    with patch("src.news_analytics.open_raw_dataset", side_effect=local_transport):
        result = get_trend(remote, **trend_kwargs())
    assert result["articles"].sum() == 3
