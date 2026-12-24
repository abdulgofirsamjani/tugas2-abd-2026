"""Wrapper reprodusibilitas dataset IndoNews (esteler-ai/idn-news-az).

Catatan nama berkas:
    Nama `prepare_flood_data.py` dipertahankan demi kompatibilitas riwayat
    repositori, namun skrip ini sepenuhnya mengarah ke dataset berita IndoNews
    (`esteler-ai/idn-news-az`) dengan skema (`date`, `link`, `title`, `text`) dan
    mendelegasikan seluruh pemrosesan ke `src.pipeline`.

Alur kerja:
1. Membaca file Parquet sumber di `data/raw/` secara rekursif (mis.
   `data/raw/data_files/20190510.parquet`..`NaT.parquet`).
2. Menjalankan deduplikasi 16-shard berbasis DuckDB dan menerbitkan snapshot
   `data/processed/<revisi>/articles-00.parquet`..`articles-15.parquet` beserta
   `validation.json` secara atomik (atau memakai ulang snapshot jika revisi sama).
3. Dengan opsi `--validate`, menghitung ulang seluruh metrik dan mencocokkannya
   terhadap `validation.json` serta metadata Parquet mentah.

Sumber resmi dataset:
    https://huggingface.co/datasets/esteler-ai/idn-news-az/tree/main/data_files

Cara menjalankan:
    python data/prepare_flood_data.py
    python data/prepare_flood_data.py --validate
    python -m src.pipeline --validate
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.pipeline import (  # noqa: E402
    COLUMNS,
    PROCESSED_DIR,
    RAW_DIR,
    prepare_dataset,
    validate_dataset,
)

DATASET_REPO = "esteler-ai/idn-news-az"
DATASET_FILES_URL = f"https://huggingface.co/datasets/{DATASET_REPO}/tree/main/data_files"
EXPECTED_COLUMNS: tuple[str, ...] = COLUMNS


def _print_summary(report: dict, snapshot_dir: Path) -> None:
    shards = report.get("parquet_files", [])
    print(f"[OK] Dataset      : {DATASET_REPO}")
    print(f"[OK] Skema        : {', '.join(EXPECTED_COLUMNS)}")
    print(f"[OK] Revisi       : {report['revision']}")
    print(f"[OK] Snapshot     : {snapshot_dir}")
    print(f"[OK] File mentah  : {report['file_count']} file ({report['source_bytes']:,} byte)")
    print(f"[OK] File shard   : {len(shards)} file Parquet")
    print(f"[OK] Baris mentah : {report['raw_rows']:,}")
    print(f"[OK] Baris unik   : {report['rows_after_dedup']:,}")
    print(f"[OK] URL unik     : {report['unique_urls']:,}")
    print(f"[OK] Rentang tgl  : {report['first_date']} s.d. {report['last_date']}")


def siapkan_data(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    *,
    memory_limit: str = "768MB",
    threads: int = 2,
    validate_only: bool = False,
) -> dict:
    """Siapkan atau validasi snapshot IndoNews melalui `src.pipeline`."""
    raw_path = Path(raw_dir).resolve()
    processed_path = Path(processed_dir).resolve()

    if validate_only:
        print(f"[VALIDATE] Memvalidasi snapshot IndoNews ({DATASET_REPO})...")
        report = validate_dataset(
            raw_path,
            processed_path,
            memory_limit=memory_limit,
            threads=threads,
        )
    else:
        print(f"[PIPELINE] Menyiapkan snapshot IndoNews ({DATASET_REPO})...")
        snapshot = prepare_dataset(
            raw_path,
            processed_path,
            memory_limit=memory_limit,
            threads=threads,
        )
        report = validate_dataset(
            raw_path,
            processed_path,
            memory_limit=memory_limit,
            threads=threads,
        )
        if report["revision"] != snapshot.revision:
            raise RuntimeError("Revisi validasi tidak cocok dengan snapshot yang baru diterbitkan.")

    _print_summary(report, processed_path / report["revision"])
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            f"Wrapper reprodusibilitas dataset IndoNews ({DATASET_REPO}) "
            "berbasis src.pipeline."
        )
    )
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR, help="Folder Parquet mentah.")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=PROCESSED_DIR,
        help="Folder keluaran snapshot terproses.",
    )
    parser.add_argument(
        "--memory-limit",
        default="768MB",
        help="Batas memori DuckDB, misalnya 768MB.",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=2,
        help="Jumlah thread DuckDB (minimal 1).",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Hanya validasi snapshot yang sudah ada tanpa membuat snapshot baru.",
    )
    args = parser.parse_args()

    try:
        siapkan_data(
            args.raw_dir,
            args.processed_dir,
            memory_limit=args.memory_limit,
            threads=args.threads,
            validate_only=args.validate,
        )
    except FileNotFoundError as exc:
        parser.exit(
            1,
            f"IndoNews Prep: {exc}\n"
            f"Pastikan file Parquet dari {DATASET_FILES_URL} sudah diletakkan di {args.raw_dir} "
            "(lihat data/README.md).\n",
        )
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"IndoNews Prep: {exc}\n")


if __name__ == "__main__":
    main()
