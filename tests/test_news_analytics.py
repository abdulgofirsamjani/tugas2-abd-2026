"""Phase 3 integration tests over small nested raw Parquet fixtures."""

from datetime import date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import polars as pl
from streamlit.testing.v1 import AppTest

from src.phase3_adapter import open_raw_dataset, resolve_raw_dataset
from src.news_analytics import (
    get_articles,
    get_dataset_info,
    get_filtered_summary,
    get_keyword_counts,
    get_length_distribution,
    get_source_domains,
    get_trend,
)


SCHEMA = {
    "date": pl.String,
    "link": pl.String,
    "title": pl.String,
    "text": pl.String,
}


class Phase3RawDatasetIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="indonews-phase3-raw-")
        cls.root = Path(cls.temp.name)
        cls.raw_dir = cls.root / "data" / "raw"
        first_dir = cls.raw_dir / "data_files" / "2019" / "part-a"
        second_dir = cls.raw_dir / "data_files" / "2020" / "part-b"
        first_dir.mkdir(parents=True)
        second_dir.mkdir(parents=True)

        first_rows = [
            (
                "2023-10-01", "https://www.example.id/a",
                "Ekonomi digital Indonesia tumbuh", "Ekonomi Indonesia tumbuh.",
            ),
            (
                "2023-10-02", "https://example.id/b",
                "Berita ekonomi dan pendidikan", "Berita pendidikan énergi tidak mereda.",
            ),
        ]
        second_rows = [
            (
                "NaT", "https://news.example.com/c",
                "Pendidikan énergi terbaru", "Informasi pendidikan terkini.",
            ),
            (
                "2023-11-01", "https://other.id/d",
                "Olahraga nasional hari ini", "Berita olahraga nasional.",
            ),
        ]
        pl.DataFrame(first_rows, schema=SCHEMA, orient="row").write_parquet(
            first_dir / "articles-a.parquet"
        )
        pl.DataFrame(second_rows, schema=SCHEMA, orient="row").write_parquet(
            second_dir / "articles-b.parquet"
        )
        cls.dataset = resolve_raw_dataset(cls.raw_dir)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_adapter_discovers_nested_raw_files_without_processed_directory(self):
        self.assertEqual(len(self.dataset.parquet_files), 2)
        self.assertTrue(all(
            path.is_relative_to(self.raw_dir.resolve()) for path in self.dataset.parquet_files
        ))
        self.assertFalse((self.root / "data" / "processed").exists())
        self.assertEqual(set(self.dataset.columns), {"date", "link", "title", "text"})

        with open_raw_dataset(self.dataset) as con:
            self.assertEqual(con.sql("SELECT COUNT(*) FROM artikel").fetchall()[0][0], 4)
            self.assertEqual(
                con.sql("SELECT COUNT(*) FROM artikel WHERE tanggal IS NULL").fetchall()[0][0], 1
            )

    def test_raw_dataset_info_and_quality_counts(self):
        info = get_dataset_info(self.dataset)
        self.assertEqual(info["total_articles"], 4)
        self.assertEqual(info["source_rows"], 4)
        self.assertIsNone(info["duplicate_rows"])
        self.assertEqual(info["unique_links"], 4)
        self.assertEqual(info["first_date"], date(2023, 10, 1))
        self.assertEqual(info["last_date"], date(2023, 11, 1))
        self.assertEqual(info["invalid_dates"], 1)
        self.assertEqual(info["file_count"], 2)
        self.assertGreater(info["source_bytes"], 0)

    def test_one_sided_date_filter_and_article_query_read_raw_columns(self):
        summary = get_filtered_summary(
            self.dataset, start_date=date(2023, 10, 2), end_date=None,
            include_undated=True, search_text="", search_field="Judul",
        )
        self.assertEqual(summary["total_articles"], 2)
        self.assertEqual(summary["dated_articles"], 2)

        articles = get_articles(
            self.dataset, start_date=None, end_date=date(2023, 10, 2),
            include_undated=True, search_text="ekonomi", search_field="Judul", limit=10,
        )
        self.assertEqual(articles.height, 2)
        self.assertEqual(articles["title"].to_list(), [
            "Berita ekonomi dan pendidikan", "Ekonomi digital Indonesia tumbuh",
        ])

        next_page = get_articles(
            self.dataset, start_date=None, end_date=None,
            include_undated=True, search_text="", search_field="Judul", limit=2, offset=2,
        )
        self.assertEqual(next_page.height, 2)

    def test_temporal_length_and_domain_aggregations(self):
        trend = get_trend(
            self.dataset, interval="Bulanan", start_date=None, end_date=None,
            include_undated=True, search_text="", search_field="Judul",
        )
        self.assertEqual(trend["articles"].sum(), 3)
        self.assertEqual(trend.height, 2)

        lengths = get_length_distribution(
            self.dataset, start_date=None, end_date=None, include_undated=True,
            search_text="", search_field="Judul",
        )
        self.assertEqual(lengths.filter(lengths["metric"] == "Judul")["articles"].sum(), 4)
        self.assertEqual(lengths.filter(lengths["metric"] == "Isi berita")["articles"].sum(), 4)

        sources = get_source_domains(
            self.dataset, start_date=None, end_date=None, include_undated=True,
            search_text="", search_field="Judul",
        )
        self.assertEqual(sources.filter(sources["domain"] == "example.id")["articles"].item(), 2)

    def test_polars_keyword_analysis_uses_raw_text(self):
        keywords = get_keyword_counts(
            self.dataset, source_field="text", start_date=None, end_date=None,
            include_undated=True, search_text="", search_field="Judul",
        )
        words = set(keywords["keyword"].to_list())
        self.assertIn("tidak", words)
        self.assertIn("énergi", words)
        self.assertNotIn("dan", words)

    def test_streamlit_navigation_filters_and_raw_status(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        with patch("src.phase3_adapter.resolve_raw_dataset", return_value=self.dataset):
            app = AppTest.from_file(str(app_path), default_timeout=30).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.radio)
            self.assertEqual(app.session_state["page"], "Beranda")
            self.assertTrue(any('data-count="4"' in item.proto.body for item in app.get("html")))
            pages = ["Beranda", "Ringkasan", "Analisis", "Eksplorasi", "Kualitas Data"]
            self.assertEqual([app.button(key=f"nav_{i}").label for i in range(5)], pages)
            app.text_input(key="news_search").set_value("ekonomi").run()
            for i, page in enumerate(pages[1:], 1):
                app.button(key=f"nav_{i}").click().run()
                self.assertFalse(app.exception, page)
                self.assertEqual(app.session_state["page"], page)
                self.assertEqual(app.text_input(key="news_search").value, "ekonomi")
                if page == "Eksplorasi":
                    self.assertEqual(len(app.dataframe[0].value), 2)
                    self.assertEqual(app.number_input(key="explorer_page").value, 1)
            self.assertTrue(any("Dataset mentah" in item.value for item in app.success))
            app.button(key="nav_0").click().run()
            self.assertEqual(app.text_input(key="home_search").value, "ekonomi")


if __name__ == "__main__":
    unittest.main()
