"""Pengujian Phase 2 dengan Parquet sintetis dan cache Streamlit lokal."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from errno import EACCES
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import polars as pl
from streamlit.testing.v1 import AppTest

from src import cache, queries, utils
from src.pipeline import discover_parquet, get_snapshot, koneksi_dataset, prepare_dataset, validate_dataset


SCHEMA = {"date": pl.String, "link": pl.String, "title": pl.String, "text": pl.String}
FIRST = ("2022-01-01", "a", "Energi dan Cuaca", "Angin angin, hujan 123.")
ROWS_A = [
    FIRST,
    ("2022-01-01", "a", "Energi dan Cuaca", "Angin dan banjir."),
    ("2022-01-03", "b", "Cuaca Ékstrem", "Hujan; tidak hujan."),
    ("NaT", "c", "Harapan energi", "Banjir 20% dan hujan."),
]
ROWS_B = [
    FIRST,
    ("2022-02-30", "d", "Angin_100%", "isi 100%_"),
    (None, None, None, None),
    ("", "  ", "", ""),
    ("2023-03-01", "e", "Baru", "Energi."),
]


def write_parquet(path, rows, schema=SCHEMA):
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, schema=schema, orient="row").write_parquet(path)


class BackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = TemporaryDirectory(prefix="indo'news-")
        cls.addClassCleanup(workspace.cleanup)
        cls.root = Path(workspace.name)
        cls.raw = cls.root / "raw"
        cls.processed = cls.root / "processed"
        write_parquet(cls.raw / "one.parquet", ROWS_A)
        write_parquet(cls.raw / "nested" / "two.PARQUET", ROWS_B)
        cls.snapshot = prepare_dataset(cls.raw, cls.processed)

    def setUp(self):
        self.con = self.enterContext(koneksi_dataset(self.snapshot))

    def test_discovery_and_validation_counts(self):
        self.assertEqual(len(discover_parquet(self.raw)), 2)
        report = validate_dataset(self.raw, self.processed)
        expected = {
            "file_count": 2, "raw_rows": 9, "rows_after_dedup": 8, "duplicate_rows": 1,
            "unique_urls": 5, "repeated_url_groups_raw": 1, "repeated_url_groups_dedup": 1,
            "valid_dates_raw": 5, "valid_dates_dedup": 4,
            "invalid_dates_raw": 4, "invalid_dates_dedup": 4,
            "first_date": "2022-01-01", "last_date": "2023-03-01",
        }
        self.assertEqual({key: report[key] for key in expected}, expected)
        for key in ("missing_raw", "missing_dedup"):
            self.assertEqual(report[key], dict.fromkeys(SCHEMA, 2))
        actual_files = [Path(path).name for path in self.snapshot.parquet_files]
        self.assertEqual(report["parquet_files"], actual_files)
        self.assertEqual(actual_files, sorted(actual_files))
        count, raw_count = self.con.sql("SELECT count(*), sum(salinan) FROM artikel").fetchone()
        self.assertEqual((count, raw_count), (8, 9))

    def test_preprocessing_reuses_existing_snapshot(self):
        previous_mtime = self.snapshot.report_path.stat().st_mtime_ns
        self.assertEqual(prepare_dataset(self.raw, self.processed), self.snapshot)
        self.assertEqual(self.snapshot.report_path.stat().st_mtime_ns, previous_mtime)

    def test_summary_and_compatibility(self):
        result = queries.query_ringkasan_dataset(self.con).row(0, named=True)
        self.assertEqual(result["total_artikel"], 8)
        self.assertEqual(result["url_unik"], 5)
        self.assertEqual(result["tanggal_puncak"], date(2022, 1, 1))
        self.assertEqual(result["volume_puncak"], 2)
        self.assertIsNotNone(result["rata_panjang_artikel"])
        self.assertEqual(queries.query_ringkasan_wilayah(self.con).row(0, named=True), result)
        with self.assertRaisesRegex(NotImplementedError, "kategori"):
            queries.query_distribusi_kategori(self.con)

    def test_temporal_aggregation(self):
        expected = {
            "1 DAY": [(date(2022, 1, 1), 2), (date(2022, 1, 3), 1), (date(2023, 3, 1), 1)],
            "1 MONTH": [(date(2022, 1, 1), 3), (date(2023, 3, 1), 1)],
            "1 YEAR": [(date(2022, 1, 1), 3), (date(2023, 1, 1), 1)],
        }
        for interval, rows in expected.items():
            with self.subTest(interval=interval):
                self.assertEqual(queries.query_agregasi_temporal(self.con, interval).rows(), rows)

    def test_date_ranges_and_invalid_dates(self):
        filtered = queries.query_filter_tanggal(self.con, "2022-01-01", date(2022, 1, 3))
        self.assertEqual(filtered.height, 3)
        self.assertEqual(queries.query_filter_tanggal(self.con).height, 4)
        filters = queries.FilterArtikel(year=2022, month=1)
        self.assertEqual(queries.query_top_n(self.con, filters=filters).height, 3)
        filters = queries.FilterArtikel(month=3)
        self.assertEqual(queries.query_top_n(self.con, filters=filters)["link"].to_list(), ["e"])
        recent = queries.query_top_n(self.con)
        self.assertEqual(recent["tanggal"].null_count(), 4)
        self.assertIn("NaT", recent["tanggal_asli"])
        self.assertIn("2022-02-30", recent["tanggal_asli"])

    def test_literal_keyword_and_projections(self):
        query = queries.query_pencarian_artikel
        self.assertEqual(query(self.con, " HUJAN ", "isi").height, 3)
        self.assertTrue(query(self.con, "hujan", "judul").is_empty())
        self.assertEqual(query(self.con, "100%_", "isi")["link"].to_list(), ["d"])
        self.assertTrue(query(self.con, "' OR 1=1 --").is_empty())
        self.assertNotIn("text", query(self.con, "angin").columns)
        result = query(self.con, "angin", n=1, include_text=True)
        self.assertIn("text", result.columns)
        self.assertEqual(result.height, 1)

    def test_url_count_histogram_and_top_n(self):
        self.assertEqual(queries.query_url_unik(self.con).item(), 5)
        filters = queries.FilterArtikel(include_invalid_dates=False)
        self.assertEqual(queries.query_url_unik(self.con, filters).item(), 3)
        histogram = queries.query_distribusi_panjang_artikel(self.con, "judul", 5, filters)
        self.assertEqual(histogram["jumlah_artikel"].sum(), 4)
        self.assertTrue(all(upper - lower == 4 for lower, upper, _ in histogram.iter_rows()))
        result = queries.query_top_n(self.con, 4, order_by="isi_terpanjang")
        self.assertEqual(result.height, 4)
        self.assertTrue(result["panjang_isi"].is_sorted(descending=True))

    def test_period_comparison_and_zero_baseline(self):
        compare = queries.query_perbandingan_periode
        self.assertEqual(
            compare(self.con, "2022-01-01", "2022-01-03", "2023-03-01", "2023-03-01").row(0),
            (3, 1, -2, -66.67),
        )
        self.assertEqual(
            compare(self.con, "2020-01-01", "2020-02-01", "2023-03-01", "2023-03-01").row(0),
            (0, 1, 1, None),
        )
        # Overlapping inclusive periods must count shared rows in both A and B.
        self.assertEqual(
            compare(self.con, "2022-01-01", "2022-01-03", "2022-01-01", "2022-01-01").row(0),
            (3, 2, -1, -33.33),
        )

    def test_empty_results_and_input_validation(self):
        filters = queries.FilterArtikel(keyword="tidak ada kata tersebut")
        summary = queries.query_ringkasan_dataset(self.con, filters).row(0, named=True)
        self.assertEqual(summary["total_artikel"], 0)
        self.assertIsNone(summary["tanggal_puncak"])
        self.assertEqual(queries.query_url_unik(self.con, filters).item(), 0)
        trend = queries.query_agregasi_temporal(self.con, filters=filters)
        self.assertEqual(trend.schema, {"periode_waktu": pl.Date, "volume": pl.Int64})
        self.assertTrue(utils.hitung_moving_average_polars(trend, interval="1 DAY").is_empty())
        self.assertTrue(queries.query_frekuensi_kata(self.con, filters=filters).is_empty())
        self.assertEqual(queries.query_pencarian_artikel(self.con, "  ").height, 8)
        for args in ({"n": 0}, {"n": 1001}, {"order_by": "tanggal; DROP VIEW artikel"}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                queries.query_top_n(self.con, **args)
        with self.assertRaises(ValueError):
            queries.query_filter_tanggal(self.con, "2023-01-01", "2022-01-01")
        with self.assertRaises(ValueError):
            queries.query_agregasi_temporal(self.con, "1 WEEK")

    def test_polars_features_and_moving_average(self):
        frame = pl.DataFrame({
            "tanggal": [date(2022, 1, 1), None], "title": ["Énergi", None], "text": ["Isi", ""],
        })
        features = utils.tambah_fitur_artikel(frame.lazy()).collect()
        self.assertEqual(features.select("tahun", "bulan", "panjang_judul", "panjang_isi").rows(),
                         [(2022, 1, 6, 3), (None, None, None, 0)])
        self.assertEqual(frame.select(utils.normalisasi_teks("title")).to_series().to_list(), ["énergi", ""])
        trend = queries.query_agregasi_temporal(
            self.con, filters=queries.FilterArtikel(year=2022)
        ).reverse()
        moving = utils.hitung_moving_average_polars(trend, window_size=2, interval="1 DAY")
        self.assertEqual(moving["periode_waktu"].to_list(), [date(2022, 1, day) for day in range(1, 4)])
        self.assertEqual(moving["volume"].to_list(), [2, 0, 1])
        self.assertEqual(moving["ma_2d"].to_list(), [None, 1.0, 0.5])

    def test_word_frequencies_and_batch_merge(self):
        self.assertEqual(queries.query_frekuensi_kata(self.con, "judul", 2).rows(), [("cuaca", 3), ("energi", 3)])
        words = dict(queries.query_frekuensi_kata(self.con, "isi").rows())
        self.assertEqual(words["hujan"], 4)
        self.assertEqual(words["tidak"], 1)
        self.assertNotIn("dan", words)
        self.assertNotIn("123", words)
        first = pl.LazyFrame({"title": ["POLA pola dan", None]})
        second = pl.LazyFrame({"title": ["pola KATA"]})
        freqs = utils.frekuensi_kata([first, second], "title")
        self.assertEqual(freqs.rows(), [("pola", 3), ("kata", 1)])

    def test_streamlit_preview(self):
        from src.phase3_adapter import resolve_raw_dataset

        app_path = Path(__file__).resolve().parents[1] / "app.py"
        dataset = resolve_raw_dataset(self.raw)
        with patch("src.phase3_adapter.resolve_raw_dataset", return_value=dataset):
            app = AppTest.from_file(str(app_path), default_timeout=30).run()
            self.assertFalse(app.exception)
            html = "".join(item.proto.body for item in app.get("html"))
            self.assertIn('data-count="9"', html)
            self.assertIn('data-count="5"', html)

            app.button(key="nav_3").click().run()  # Eksplorasi
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["page"], "Eksplorasi")
            self.assertEqual(len(app.dataframe), 1)
            self.assertEqual(len(app.dataframe[0].value), 9)

        with patch("src.phase3_adapter.resolve_raw_dataset",
                   side_effect=FileNotFoundError("Jalankan pipeline.")):
            app = AppTest.from_file(str(app_path), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(
            app.error[0].value,
            "Arsip berita tidak tersedia. Periksa berkas Parquet di data/raw/.",
        )
        self.assertEqual(app.text[0].value, "Jalankan pipeline.")


class PipelineEdgeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory(prefix="indonews-edge-")))
        self.raw = root / "raw"
        self.processed = root / "processed"

    def test_empty_directory_and_wrong_schema(self):
        with self.assertRaises(FileNotFoundError):
            prepare_dataset(self.raw, self.processed)
        write_parquet(self.raw / "good.parquet", ROWS_A)
        write_parquet(self.raw / "nested" / "wrong.parquet", [("x",)], {"title": pl.String})
        with self.assertRaisesRegex(ValueError, "Skema"):
            prepare_dataset(self.raw, self.processed)
        self.assertEqual(list(self.processed.iterdir()), [])

    def test_empty_parquet_dataset(self):
        write_parquet(self.raw / "empty.parquet", [])
        snapshot = prepare_dataset(self.raw, self.processed)
        report = validate_dataset(self.raw, self.processed)
        self.assertEqual((report["raw_rows"], report["rows_after_dedup"], report["unique_urls"]), (0, 0, 0))
        with koneksi_dataset(snapshot) as con:
            self.assertTrue(queries.query_top_n(con).is_empty())

    def test_concurrent_publication(self):
        write_parquet(self.raw / "shared.parquet", ROWS_A)
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(prepare_dataset, self.raw, self.processed)
            second = executor.submit(prepare_dataset, self.raw, self.processed)
            self.assertEqual(first.result(), second.result())
        self.assertEqual(len(list(self.processed.iterdir())), 1)
        self.assertEqual(validate_dataset(self.raw, self.processed)["raw_rows"], 4)

    @unittest.skipUnless(os.name == "nt", "Memeriksa ACL Windows.")
    def test_published_snapshot_inherits_output_acl(self):
        write_parquet(self.raw / "one.parquet", ROWS_A)
        snapshot = prepare_dataset(self.raw, self.processed)
        reference = self.processed / "native"
        reference.mkdir()
        (reference / "validation.json").touch()
        acl_file = self.processed.parent / "acl.txt"

        def save_dacl(path):
            subprocess.run(
                ["icacls.exe", str(path), "/save", str(acl_file), "/q"],
                check=True, capture_output=True,
            )
            return acl_file.read_text(encoding="utf-16-le").splitlines()[1]

        self.assertEqual(save_dacl(snapshot.directory), save_dacl(reference))
        self.assertEqual(save_dacl(snapshot.report_path), save_dacl(reference / "validation.json"))

    def test_unreadable_report_is_preserved(self):
        write_parquet(self.raw / "one.parquet", ROWS_A)
        snapshot = prepare_dataset(self.raw, self.processed)
        original = snapshot.report_path.read_bytes()
        denied = PermissionError(EACCES, "Access is denied", str(snapshot.report_path))
        with patch.object(Path, "read_text", side_effect=denied):
            for command in (prepare_dataset, validate_dataset):
                with self.subTest(command=command.__name__), self.assertRaises(PermissionError):
                    command(self.raw, self.processed)
        self.assertEqual(snapshot.report_path.read_bytes(), original)
        self.assertEqual(list(self.processed.iterdir()), [snapshot.directory])

    def test_report_write_failure_keeps_previous_snapshot(self):
        write_parquet(self.raw / "one.parquet", ROWS_A)
        previous = prepare_dataset(self.raw, self.processed)
        original_report = previous.report_path.read_bytes()
        write_parquet(self.raw / "two.parquet", ROWS_B)

        def interrupted_write(report, output, **kwargs):
            output.write("{")
            raise PermissionError(EACCES, "Access is denied", output.name)

        with patch("src.pipeline.json.dump", side_effect=interrupted_write):
            with self.assertRaises(PermissionError):
                prepare_dataset(self.raw, self.processed)
        self.assertEqual(list(self.processed.iterdir()), [previous.directory])
        self.assertEqual(previous.report_path.read_bytes(), original_report)
        current = prepare_dataset(self.raw, self.processed)
        self.assertNotEqual(current, previous)
        self.assertEqual(validate_dataset(self.raw, self.processed)["raw_rows"], 9)

    def test_cache_hit_filter_miss_and_source_invalidation(self):
        write_parquet(self.raw / "one.parquet", ROWS_A)
        snapshot = prepare_dataset(self.raw, self.processed)
        cached = cache.cached_ringkasan_dataset
        cached.clear()
        self.addCleanup(cached.clear)
        with patch("src.cache.query_ringkasan_dataset", wraps=queries.query_ringkasan_dataset) as query:
            self.assertEqual(cached(snapshot)["total_artikel"].item(), 4)
            self.assertEqual(cached(snapshot)["total_artikel"].item(), 4)
            self.assertEqual(query.call_count, 1)
            self.assertEqual(cached(snapshot, queries.FilterArtikel(year=2022))["total_artikel"].item(), 3)
            self.assertEqual(query.call_count, 2)

            write_parquet(self.raw / "new.parquet", ROWS_B)
            with self.assertRaises(FileNotFoundError):
                get_snapshot(self.raw, self.processed)
            refreshed = prepare_dataset(self.raw, self.processed)
            self.assertNotEqual(refreshed.revision, snapshot.revision)
            self.assertEqual(cached(refreshed)["total_artikel"].item(), 8)
            self.assertEqual(query.call_count, 3)
            self.assertEqual(cached(snapshot)["total_artikel"].item(), 4)
            self.assertEqual(query.call_count, 3)

    def test_cached_trend_respects_month_only_filter(self):
        write_parquet(self.raw / "one.parquet", [
            *ROWS_A,
            ("2023-03-01", "e", "Di luar bulan", "Isi."),
            ("2024-01-01", "f", "Awal bulan", "Isi."),
            ("2024-01-03", "g", "Lanjutan", "Isi."),
        ])
        snapshot = prepare_dataset(self.raw, self.processed)
        filters = queries.FilterArtikel(month=1)
        daily = cache.cached_tren_artikel(snapshot, "1 DAY", filters, window_size=2)
        self.assertEqual(daily.rows(), [
            (date(2022, 1, 1), 2, None),
            (date(2022, 1, 2), 0, 1.0),
            (date(2022, 1, 3), 1, 0.5),
            (date(2024, 1, 1), 1, None),
            (date(2024, 1, 2), 0, 0.5),
            (date(2024, 1, 3), 1, 0.5),
        ])
        monthly = cache.cached_tren_artikel(snapshot, "1 MONTH", filters, window_size=2)
        self.assertEqual(monthly.rows(), [(date(2022, 1, 1), 3, None), (date(2024, 1, 1), 2, None)])
        yearly = cache.cached_tren_artikel(snapshot, "1 YEAR", filters, window_size=2)
        self.assertEqual(yearly.rows(), [
            (date(2022, 1, 1), 3, None),
            (date(2023, 1, 1), 0, 1.5),
            (date(2024, 1, 1), 2, 1.0),
        ])


if __name__ == "__main__":
    unittest.main()
