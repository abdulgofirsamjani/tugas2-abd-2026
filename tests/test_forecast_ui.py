"""Integrasi halaman Streamlit memakai Parquet sintetis dan artefak kecil."""

import csv
import io
import json
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import polars as pl
from streamlit.testing.v1 import AppTest

from src.phase3_adapter import RawDataset, resolve_raw_dataset
from src.ui.charts import length_histogram
from src.ui.formatting import source_kind

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def fixtures(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    rows = [
        (str(date(2023, 1, 1) + timedelta(days=i)),
         f"https://example.id/{i}", f"Ekonomi berita {i}", "Ekonomi dan berita Indonesia.")
        for i in range(55)
    ]
    pl.DataFrame(rows, schema=["date", "link", "title", "text"],
                 orient="row").write_parquet(raw / "part.parquet")
    artifact_dir = tmp_path / "forecasting"
    artifact_dir.mkdir()
    pl.DataFrame({
        "date": [date(2023, 2, 24), date(2023, 2, 25)],
        "split": ["validation", "test"],
        "actual_articles": [100, 120],
        "persistence": [90.0, 100.0],
        "seasonal_naive_7d": [98.0, 118.0],
        "random_forest": [95.0, 110.0],
    }).write_parquet(artifact_dir / "forecast_predictions.parquet")
    scores = {
        "persistence": {"mae": 10.0, "rmse": 10.0, "r2": 0.0},
        "seasonal_naive_7d": {"mae": 2.0, "rmse": 2.0, "r2": 0.8},
        "random_forest": {"mae": 5.0, "rmse": 5.0, "r2": 0.5},
    }
    (artifact_dir / "forecast_metrics.json").write_text(
        json.dumps({"validation": scores, "test": scores}), encoding="utf-8"
    )
    (artifact_dir / "forecast_metadata.json").write_text(json.dumps({
        "best_method_by_validation_mae": "seasonal_naive_7d",
        "splits": {
            "train": {"start": "2023-01-01", "end": "2023-01-31", "samples": 31},
            "validation": {"start": "2023-02-01", "end": "2023-02-24", "samples": 24},
            "test": {"start": "2023-02-25", "end": "2023-02-25", "samples": 1},
        },
    }), encoding="utf-8")
    return resolve_raw_dataset(raw), artifact_dir


def test_every_page_analysis_segment_and_explorer(tmp_path):
    dataset, artifact_dir = fixtures(tmp_path)
    with patch("src.phase3_adapter.resolve_raw_dataset", return_value=dataset), \
         patch("src.ui.forecasting.ARTIFACT_DIR", artifact_dir):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        assert not app.exception
        app.button(key="nav_1").click().run()
        assert not app.exception
        graph_count = len(app.get("plotly_chart"))
        assert len(app.metric) == 3
        assert any(item.proto.body.count('<li>') == 5 and '55' in item.proto.body
                   and 'example.id' in item.proto.body
                   for item in app.get("html"))
        app.button(key="nav_2").click().run()
        assert not app.exception
        for segment in ("Tren", "Distribusi teks", "Kata populer", "Sumber", "Forecasting"):
            app.segmented_control(key="analysis_segment").set_value(segment).run()
            assert not app.exception, segment
            graph_count += len(app.get("plotly_chart"))
            if segment == "Distribusi teks":
                assert len(app.get("plotly_chart")) == 3
        assert graph_count >= 6
        assert app.selectbox(key="forecast_method").value == "Seasonal Naive (7 hari)"
        assert len(app.get("plotly_chart")) == 1
        assert len(app.metric) == 3
        assert len(app.dataframe[0].value) == 3
        assert any("Train: 2023-01-01" in item.value for item in app.caption)
        assert any("Validation: 2023-02-01" in item.value for item in app.caption)
        assert any("Test: 2023-02-25" in item.value for item in app.caption)
        assert any("Seasonal Naive 7 hari dipilih" in item.value for item in app.info)
        app.selectbox(key="forecast_method").set_value("Random Forest").run()
        assert not app.exception
        assert app.metric[0].value == "5,00"
        app.text_input(key="news_search").set_value("Ekonomi").run()
        app.selectbox(key="row_limit").set_value(50).run()
        app.button(key="nav_3").click().run()
        assert not app.exception
        assert app.text_input(key="news_search").value == "Ekonomi"
        assert len(app.dataframe[0].value) == 50
        assert app.button(key="explorer_next").disabled is False
        app.button(key="explorer_next").click().run()
        assert len(app.dataframe[0].value) == 5
        assert any(item.proto.label == "Unduh halaman ini sebagai CSV"
                   and item.proto.url.endswith(".csv")
                   for item in app.get("download_button"))
        app.button(key="nav_4").click().run()
        assert not app.exception


def test_histogram_uses_aggregated_length_bins():
    frame = pl.DataFrame({
        "metric": ["Isi berita", "Isi berita", "Isi berita"],
        "length_bin": [0, 1000, 20000],
        "articles": [2, 3, 1],
    })
    figure = length_histogram(frame)
    assert figure.data[0].type == "histogram"
    assert list(figure.data[0].x) == [500, 1500, 20500]
    assert sum(figure.data[0].y) == 6
    assert figure.layout.xaxis.title.text and figure.layout.yaxis.title.text


def test_csv_payload_matches_filtered_second_page(tmp_path):
    dataset, artifact_dir = fixtures(tmp_path)
    pl.DataFrame({
        "date": ["2023-03-01", "2023-03-02"],
        "link": ["https://example.id/olahraga-1", "https://example.id/olahraga-2"],
        "title": ["Olahraga satu", "Olahraga dua"],
        "text": ["Olahraga", "Olahraga"],
    }).write_parquet(tmp_path / "raw" / "extra.parquet")
    dataset = resolve_raw_dataset(tmp_path / "raw")
    captured = []

    def capture_download(label, *, data, file_name, mime, on_click):
        captured.append((data, file_name, mime))

    with patch("src.phase3_adapter.resolve_raw_dataset", return_value=dataset), \
         patch("src.ui.forecasting.ARTIFACT_DIR", artifact_dir), \
         patch("src.ui.explorer.st.download_button", side_effect=capture_download):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        app.text_input(key="news_search").set_value("Ekonomi").run()
        app.selectbox(key="row_limit").set_value(50).run()
        app.button(key="nav_3").click().run()
        assert not app.exception
        assert len(app.dataframe[0].value) == 50
        app.button(key="explorer_next").click().run()
        assert not app.exception
        table = app.dataframe[0].value
        assert len(table) == 5
        payload, filename, mime = captured[-1]
        assert payload.startswith(bytes.fromhex("efbbbf"))
        rows = list(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))))
        assert len(rows) == 5
        assert list(rows[0]) == ["date", "title", "link", "title_chars", "body_chars"]
        assert [row["title"] for row in rows] == list(table["title"])
        assert [row["link"] for row in rows] == list(table["link"])
        assert all("Ekonomi" in row["title"] for row in rows)
        assert filename.endswith("_2.csv") and mime == "text/csv"


def test_snapshot_labels_and_global_keyword_notice(tmp_path):
    dataset, artifact_dir = fixtures(tmp_path)
    raw = pl.read_parquet(dataset.parquet_files[0])
    processed = tmp_path / "processed"
    processed.mkdir()
    path = processed / "indonesian_news_dashboard.parquet"
    snapshot = raw.select(
        "date", "link", "title",
        pl.col("title").str.len_chars().alias("title_chars"),
        pl.col("text").str.len_chars().alias("body_chars"),
        pl.lit("example.id").alias("domain"),
    )
    snapshot.write_parquet(path)
    metadata = processed / "validation_dashboard.json"
    metadata.write_text(json.dumps({
        "total_rows": 55, "unique_urls": 55,
        "date_range": {"start": "2023-01-01", "end": "2023-02-24"},
        "file_size_bytes": path.stat().st_size, "invalid_dates": 0,
        "missing_titles": 0, "missing_bodies": 0, "missing_links": 0,
        "avg_title_chars": 17, "avg_body_chars": 29, "file_count": 1,
        "keywords": {
            "title": [{"keyword": "ekonomi", "frequency": 55}],
            "text": [{"keyword": "berita", "frequency": 55}],
        },
    }), encoding="utf-8")
    dashboard = RawDataset(
        directory=processed, parquet_files=(path,), revision="snapshot-fixture",
        columns=tuple(snapshot.columns), source=str(path), dashboard=True,
        validation_file=metadata,
    )
    assert source_kind(dashboard) == "Dashboard snapshot"
    assert source_kind(dataset) == "Raw dataset"
    processed_columns = (*dataset.columns, "tanggal", "panjang_isi", "salinan")
    assert source_kind(RawDataset(
        directory=None, parquet_files=(), revision="processed-fixture",
        columns=processed_columns, source="processed.parquet",
    )) == "Processed dataset"
    with patch("src.phase3_adapter.resolve_raw_dataset", return_value=dashboard), \
         patch("src.ui.forecasting.ARTIFACT_DIR", artifact_dir):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        assert not app.exception
        assert any("artikel setelah deduplikasi" in item.proto.body for item in app.get("html"))
        app.button(key="nav_4").click().run()
        assert not app.exception
        assert any("Dashboard snapshot" in item.value for item in app.success)
        assert any("tidak menyimpan kolom text" in item.value for item in app.caption)
        app.button(key="nav_2").click().run()
        app.segmented_control(key="analysis_segment").set_value("Kata populer").run()
        assert not app.exception
        assert any("agregat global offline" in item.value for item in app.caption)
        app.selectbox(key="keyword_source").set_value("Isi berita").run()
        assert not app.exception
        assert any("pencarian isi berita tidak tersedia" in item.value for item in app.caption)
        app.text_input(key="news_search").set_value("Olahraga").run()
        assert not app.exception
        assert any("Filter tanggal dan kata kunci dashboard tidak mengubah" in item.value
                   for item in app.caption)


def test_forecasting_missing_artifact_does_not_break_other_pages(tmp_path):
    dataset, _ = fixtures(tmp_path)
    with patch("src.phase3_adapter.resolve_raw_dataset", return_value=dataset), \
         patch("src.ui.forecasting.ARTIFACT_DIR", tmp_path / "absent"):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        app.button(key="nav_2").click().run()
        app.segmented_control(key="analysis_segment").set_value("Forecasting").run()
        assert not app.exception
        assert any("Artefak forecasting offline belum tersedia" in item.value
                   for item in app.info)
        app.button(key="nav_0").click().run()
        assert not app.exception
