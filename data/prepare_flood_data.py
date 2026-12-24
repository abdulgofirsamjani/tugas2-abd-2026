"""Skrip penyiapan dataset banjir Siaga Pantura untuk kebutuhan tugas/eksperimen.

Menjalankan alur idempoten berikut:
1. Mengunduh dataset mentah ke `data/raw/flood_dataset.parquet` (lewati jika sudah ada).
2. Memvalidasi skema, membersihkan tipe data, dan melakukan deduplikasi dengan Polars LazyFrame.
3. Mengurutkan serta menulis ulang Parquet terkompresi ZSTD menggunakan DuckDB ke
   `data/processed/flood_sorted.parquet`.

Cara menjalankan (reprodusibilitas):
- Dari root repositori:
    python data/prepare_flood_data.py
    python data/prepare_flood_data.py --force
- Langsung dari folder `data/`:
    cd data
    python prepare_flood_data.py
    python prepare_flood_data.py --force

Catatan:
- Folder `data/raw/` dan `data/processed/` sudah tercakup di `.gitignore` agar file
  Parquet berukuran besar tidak ikut ter-commit ke repositori.
- Skrip ini berdiri sendiri dan tidak mengubah pipeline dataset utama repositori.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import urllib.request

import duckdb
import polars as pl


DATA_DIR = Path(__file__).resolve().parent
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

SOURCE_URL = (
    "https://huggingface.co/datasets/ethanchrstian/siaga-pantura-hazard-data"
    "/resolve/main/flood_dataset.parquet"
)
RAW_PARQUET = RAW_DIR / "flood_dataset.parquet"
PROCESSED_PARQUET = PROCESSED_DIR / "flood_sorted.parquet"

EXPECTED_COLUMNS: tuple[str, ...] = (
    "district_id",
    "date",
    "year",
    "month",
    "rain_1d",
    "rain_3d",
    "rain_7d",
    "rain_30d",
    "disc_now",
    "disc_7d_mean",
    "disc_change_3d",
    "coastal",
    "flood_label",
)

FLOAT_COLUMNS: tuple[str, ...] = (
    "rain_1d",
    "rain_3d",
    "rain_7d",
    "rain_30d",
    "disc_now",
    "disc_7d_mean",
    "disc_change_3d",
)
BINARY_COLUMNS: tuple[str, ...] = ("coastal", "flood_label")
ROW_GROUP_SIZE = 122880


def _size_mb(path: Path) -> float:
    return path.stat().st_size / (1024 * 1024)


def _sql_path(path: Path) -> str:
    """Format path menjadi literal string SQL DuckDB yang aman di Windows/POSIX."""
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def _part_path(target: Path) -> Path:
    return target.with_suffix(".parquet.part")


def download_raw_parquet(
    url: str = SOURCE_URL,
    dest: Path | str = RAW_PARQUET,
    force: bool = False,
) -> Path:
    """Unduh file Parquet mentah secara idempoten melalui file `.parquet.part` atomik."""
    dest_path = Path(dest)
    if not force and dest_path.is_file() and dest_path.stat().st_size > 0:
        print(f"[SKIP] File mentah sudah tersedia: {dest_path} ({_size_mb(dest_path):.2f} MB)")
        return dest_path

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = _part_path(dest_path)

    print(f"[DOWNLOAD] Mengunduh {url} -> {dest_path}")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "tugas2-abd-2026-data-prep/1.0"},
    )
    try:
        with urllib.request.urlopen(request) as response, tmp_path.open("wb") as handle:
            shutil.copyfileobj(response, handle, length=1024 * 1024)
        if not tmp_path.is_file() or tmp_path.stat().st_size == 0:
            raise RuntimeError(f"Hasil unduhan kosong: {url}")
        tmp_path.replace(dest_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    print(f"[OK] Unduhan selesai: {dest_path} ({_size_mb(dest_path):.2f} MB)")
    return dest_path


def _date_expression(dtype: pl.DataType) -> pl.Expr:
    if dtype in (pl.Utf8, pl.String):
        return (
            pl.col("date")
            .str.strip_chars()
            .str.to_date(strict=False)
            .alias("date")
        )
    return pl.col("date").cast(pl.Date, strict=False).alias("date")


def _print_summary(parquet_path: Path) -> None:
    with duckdb.connect() as con:
        total_rows, unique_districts, min_date, max_date, positive_labels = con.execute(
            f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT district_id) AS unique_districts,
                MIN(date) AS min_date,
                MAX(date) AS max_date,
                COALESCE(SUM(CASE WHEN flood_label = 1 THEN 1 ELSE 0 END), 0) AS positive_labels
            FROM read_parquet({_sql_path(parquet_path)})
            """
        ).fetchone()

    pct_positive = (positive_labels / total_rows * 100.0) if total_rows else 0.0
    print(f"[RINGKASAN] File           : {parquet_path}")
    print(f"[RINGKASAN] Ukuran         : {_size_mb(parquet_path):.2f} MB")
    print(f"[RINGKASAN] Total baris    : {total_rows:,}")
    print(f"[RINGKASAN] Kecamatan unik : {unique_districts:,}")
    print(f"[RINGKASAN] Rentang tanggal: {min_date} s.d. {max_date}")
    print(f"[RINGKASAN] Label positif  : {positive_labels:,} ({pct_positive:.2f}%)")


def clean_and_sort_parquet(
    raw_path: Path | str = RAW_PARQUET,
    out_path: Path | str = PROCESSED_PARQUET,
    force: bool = False,
) -> Path:
    """Validasi, bersihkan, deduplikasi (Polars), dan urutkan (DuckDB ZSTD)."""
    raw_file = Path(raw_path)
    out_file = Path(out_path)

    if not raw_file.is_file() or raw_file.stat().st_size == 0:
        raise FileNotFoundError(
            f"File mentah tidak ditemukan atau kosong: {raw_file}. "
            "Jalankan download_raw_parquet() terlebih dahulu."
        )

    if not force and out_file.is_file() and out_file.stat().st_size > 0:
        print(f"[SKIP] File terproses sudah tersedia: {out_file} ({_size_mb(out_file):.2f} MB)")
        return out_file

    lazy_raw = pl.scan_parquet(raw_file)
    schema = lazy_raw.collect_schema()
    schema_names = schema.names()
    missing = [col for col in EXPECTED_COLUMNS if col not in schema_names]
    if missing:
        raise ValueError(
            f"Skema tidak lengkap pada {raw_file}. Kolom hilang: {', '.join(missing)}"
        )

    out_file.parent.mkdir(parents=True, exist_ok=True)
    tmp_clean = out_file.with_suffix(".clean.parquet.part")
    tmp_sorted = _part_path(out_file)

    try:
        print(f"[CLEAN] Membersihkan dan mendeduplikasi {raw_file} dengan Polars...")
        cleaned = (
            lazy_raw.select(list(EXPECTED_COLUMNS))
            .with_columns(
                pl.col("district_id")
                .cast(pl.Utf8, strict=False)
                .str.strip_chars()
                .alias("district_id"),
                _date_expression(schema["date"]),
                *(
                    pl.col(col).cast(pl.Float64, strict=False).alias(col)
                    for col in FLOAT_COLUMNS
                ),
                *(
                    pl.col(col).cast(pl.Int8, strict=False).alias(col)
                    for col in BINARY_COLUMNS
                ),
            )
            .filter(
                pl.col("district_id").is_not_null()
                & (pl.col("district_id") != "")
                & pl.col("date").is_not_null()
                & pl.col("coastal").is_in([0, 1])
                & pl.col("flood_label").is_in([0, 1])
            )
            .with_columns(
                pl.coalesce(
                    pl.col("year").cast(pl.Int32, strict=False),
                    pl.col("date").dt.year().cast(pl.Int32),
                ).alias("year"),
                pl.coalesce(
                    pl.col("month").cast(pl.Int8, strict=False),
                    pl.col("date").dt.month().cast(pl.Int8),
                ).alias("month"),
            )
            .select(list(EXPECTED_COLUMNS))
            .unique(subset=["district_id", "date"], keep="first")
        )
        cleaned.sink_parquet(tmp_clean)

        print(f"[SORT] Mengurutkan dan menulis Parquet ZSTD ke {out_file} dengan DuckDB...")
        with duckdb.connect() as con:
            con.execute(
                f"""
                COPY (
                    SELECT *
                    FROM read_parquet({_sql_path(tmp_clean)})
                    ORDER BY date ASC, district_id ASC
                )
                TO {_sql_path(tmp_sorted)}
                (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE {ROW_GROUP_SIZE})
                """
            )

        tmp_sorted.replace(out_file)
    finally:
        for temp_file in (tmp_clean, tmp_sorted):
            if temp_file.exists():
                temp_file.unlink(missing_ok=True)

    _print_summary(out_file)
    return out_file


def siapkan_data(path: Path | str = PROCESSED_PARQUET, force: bool = False) -> Path:
    """Siapkan dataset akhir: unduh mentah lalu bersihkan/urutkan jika belum tersedia."""
    out_file = Path(path)
    if not force and out_file.is_file() and out_file.stat().st_size > 0:
        print(f"[SKIP] Dataset siap pakai sudah tersedia: {out_file} ({_size_mb(out_file):.2f} MB)")
        return out_file

    raw_file = download_raw_parquet(SOURCE_URL, RAW_PARQUET, force=force)
    return clean_and_sort_parquet(raw_file, out_file, force=force)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Unduh, bersihkan, deduplikasi, dan urutkan dataset banjir Siaga Pantura "
            "ke data/processed/flood_sorted.parquet."
        )
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Paksa unduh ulang dan proses ulang meskipun file output sudah ada.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    siapkan_data(PROCESSED_PARQUET, force=args.force)


if __name__ == "__main__":
    main()
