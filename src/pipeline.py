"""Preprocessing lokal dan validasi dataset Indonesian News AZ."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory
from uuid import uuid4

import duckdb


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
COLUMNS = ("date", "link", "title", "text")
SCHEMA = {column: "VARCHAR" for column in COLUMNS}
FORMAT_VERSION = 1
DATE_SQL = """
    CASE WHEN regexp_full_match(trim(date), '[0-9]{4}-[0-9]{2}-[0-9]{2}')
         THEN TRY_CAST(trim(date) AS DATE) END
"""


@dataclass(frozen=True)
class DatasetSnapshot:
    """Lokasi artefak tetap untuk satu versi sumber data."""

    directory: Path
    revision: str

    @property
    def parquet_files(self) -> list[str]:
        return [str(path) for path in sorted(self.directory.glob("articles-*.parquet"))]

    @property
    def report_path(self) -> Path:
        return self.directory / "validation.json"


def discover_parquet(raw_dir: Path) -> list[Path]:
    files = sorted(
        path for path in raw_dir.rglob("*")
        if path.is_file() and path.suffix.lower() == ".parquet"
    )
    if not files:
        raise FileNotFoundError(f"Tidak ada file Parquet di {raw_dir}.")
    return files


def _source_revision(raw: Path, files: list[Path]) -> str:
    fingerprint = sha256(f"indonews-v{FORMAT_VERSION}\n".encode())
    for path in files:
        stat = path.stat()
        entry = (path.relative_to(raw).as_posix(), stat.st_size, stat.st_mtime_ns)
        fingerprint.update(json.dumps(entry).encode())
        fingerprint.update(b"\n")
    return fingerprint.hexdigest()


def _snapshot(processed: Path, revision: str) -> DatasetSnapshot:
    return DatasetSnapshot(processed / revision, revision)


def _read_report(snapshot: DatasetSnapshot) -> dict:
    report = json.loads(snapshot.report_path.read_text(encoding="utf-8"))
    actual_files = [Path(path).name for path in snapshot.parquet_files]
    if (
        not isinstance(report, dict)
        or report.get("revision") != snapshot.revision
        or not actual_files
        or report.get("parquet_files") != actual_files
    ):
        raise ValueError(f"Artefak preprocessing tidak lengkap di {snapshot.directory}.")
    return report


def get_snapshot(raw_dir: Path = RAW_DIR, processed_dir: Path = PROCESSED_DIR) -> DatasetSnapshot:
    """Temukan artefak yang sesuai dengan versi file mentah saat ini."""
    raw = Path(raw_dir).resolve()
    files = discover_parquet(raw)
    snapshot = _snapshot(Path(processed_dir).resolve(), _source_revision(raw, files))
    try:
        _read_report(snapshot)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            "Dataset belum diproses atau sumber berubah. Jalankan python -m src.pipeline."
        ) from exc
    return snapshot


@contextmanager
def _staging_directory(processed: Path):
    # On Windows, TemporaryDirectory uses a private ACL that can survive a rename.
    # Use ordinary mkdir so a published snapshot inherits the output folder's ACL.
    stage = processed / f".build-{uuid4().hex}"
    stage.mkdir()
    try:
        yield stage
    finally:
        if stage.resolve() != stage:
            raise RuntimeError(f"Lokasi staging berubah: {stage}")
        rmtree(stage)


@contextmanager
def _connection(memory_limit: str, threads: int, temp_directory: Path | None = None):
    if threads < 1:
        raise ValueError("Jumlah thread harus minimal 1.")
    config = {
        "memory_limit": memory_limit,
        "threads": threads,
        "preserve_insertion_order": False,
    }
    if temp_directory is not None:
        config["temp_directory"] = str(temp_directory)
    with duckdb.connect(config=config) as con:
        yield con


@contextmanager
def koneksi_dataset(snapshot: DatasetSnapshot, *, memory_limit: str = "768MB", threads: int = 2):
    """Koneksi DuckDB dengan view artikel yang membaca Parquet hasil pipeline."""
    with TemporaryDirectory(prefix="indonews-query-") as temporary:
        with _connection(memory_limit, threads, Path(temporary)) as con:
            con.read_parquet(snapshot.parquet_files).create_view("artikel")
            yield con


def _validate_schema(con: duckdb.DuckDBPyConnection, files: list[str]) -> None:
    schemas = {path: [] for path in files}
    for path, column, dtype, children in con.execute(
        "SELECT file_name, name, duckdb_type, num_children FROM parquet_schema(?)", [files]
    ).fetchall():
        if dtype is not None or children is None:
            schemas[path].append((column, dtype))
        elif children != len(COLUMNS):
            raise ValueError(f"Skema Parquet tidak sesuai di {path}. Diharapkan {SCHEMA}.")
    for path, columns in schemas.items():
        if len(columns) != len(COLUMNS) or dict(columns) != SCHEMA:
            raise ValueError(f"Skema Parquet tidak sesuai di {path}. Diharapkan {SCHEMA}, ditemukan {columns}.")


def _raw_rows(con: duckdb.DuckDBPyConnection, files: list[str]) -> int:
    return con.execute("SELECT SUM(num_rows) FROM parquet_file_metadata(?)", [files]).fetchone()[0]


def _measure(con: duckdb.DuckDBPyConnection) -> dict:
    fields = [
        "COUNT(*) AS rows_after_dedup",
        "COALESCE(SUM(salinan), 0)::BIGINT AS raw_rows",
        "COUNT(tanggal) AS valid_dates_dedup",
        "COUNT(*) FILTER (WHERE tanggal IS NULL) AS invalid_dates_dedup",
        "COALESCE(SUM(salinan) FILTER (WHERE tanggal IS NOT NULL), 0)::BIGINT AS valid_dates_raw",
        "COALESCE(SUM(salinan) FILTER (WHERE tanggal IS NULL), 0)::BIGINT AS invalid_dates_raw",
        "MIN(tanggal)::VARCHAR AS first_date",
        "MAX(tanggal)::VARCHAR AS last_date",
    ]
    for column in COLUMNS:
        missing = f"({column} IS NULL OR trim({column}) = '')"
        fields.extend([
            f"COUNT(*) FILTER (WHERE {missing}) AS missing_{column}_dedup",
            f"COALESCE(SUM(salinan) FILTER (WHERE {missing}), 0)::BIGINT AS missing_{column}_raw",
        ])
    result = con.execute(f"SELECT {', '.join(fields)} FROM artikel")
    report = dict(zip((field[0] for field in result.description), result.fetchone()))
    for suffix in ("raw", "dedup"):
        report[f"missing_{suffix}"] = {
            column: report.pop(f"missing_{column}_{suffix}") for column in COLUMNS
        }

    urls = con.execute("""
        SELECT COUNT(*) AS unique_urls,
               COUNT(*) FILTER (WHERE raw_copies > 1) AS repeated_url_groups_raw,
               COUNT(*) FILTER (WHERE unique_rows > 1) AS repeated_url_groups_dedup
        FROM (
            SELECT COUNT(*) AS unique_rows, SUM(salinan) AS raw_copies
            FROM artikel
            WHERE link IS NOT NULL AND trim(link) <> ''
            GROUP BY link
        )
    """)
    report.update(zip((field[0] for field in urls.description), urls.fetchone()))
    report["duplicate_rows"] = report["raw_rows"] - report["rows_after_dedup"]
    return report


def _sql_path(path: Path) -> str:
    # COPY requires a literal destination. Escape single quotes in filesystem paths.
    return "'" + str(path).replace("'", "''") + "'"


def _bucket_id(partition: Path) -> int:
    return int(partition.name.split("=", 1)[1])


def _deduplicate(con: duckdb.DuckDBPyConnection, files: list[str], stage: Path, output: Path) -> None:
    # Equal links always share a bucket. GROUP BY still compares all four original values.
    con.read_parquet(files, union_by_name=True).create_view("sumber")
    buckets = stage / "buckets"
    con.execute("SET partitioned_write_flush_threshold = 16384")
    con.execute(f"""
        COPY (
            SELECT date, link, title, text, hash(link) % 16 AS bucket
            FROM sumber
        ) TO {_sql_path(buckets)}
        (FORMAT PARQUET, PARTITION_BY (bucket), COMPRESSION LZ4_RAW, ROW_GROUP_SIZE 8192)
    """)
    partitions = []
    for partition in sorted(buckets.glob("bucket=*"), key=_bucket_id):
        inputs = [str(path) for path in sorted(partition.glob("*.parquet"))]
        if inputs:
            partitions.append((_bucket_id(partition), inputs))
    if not partitions:
        partitions = [(0, [])]
    for bucket_id, inputs in partitions:
        if inputs:
            con.read_parquet(inputs, hive_partitioning=False).create_view("partisi", replace=True)
        else:
            con.sql("SELECT date, link, title, text FROM sumber LIMIT 0").create_view("partisi", replace=True)
        destination = output / f"articles-{bucket_id:02d}.parquet"
        con.execute(f"""
            COPY (
                SELECT date, link, title, text,
                       {DATE_SQL} AS tanggal,
                       length(title) AS panjang_judul,
                       length(text) AS panjang_isi,
                       COUNT(*) AS salinan
                FROM partisi
                GROUP BY date, link, title, text
                ORDER BY tanggal NULLS LAST
            ) TO {_sql_path(destination)}
            (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 8192)
        """)


def prepare_dataset(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    *,
    memory_limit: str = "768MB",
    threads: int = 2,
) -> DatasetSnapshot:
    """Buat satu snapshot Parquet dan laporannya, atau pakai ulang versi yang tersedia."""
    raw = Path(raw_dir).resolve()
    processed = Path(processed_dir).resolve()
    if processed.is_relative_to(raw):
        raise ValueError("Folder hasil preprocessing harus berada di luar folder data mentah.")
    sources = discover_parquet(raw)
    revision = _source_revision(raw, sources)
    snapshot = _snapshot(processed, revision)
    try:
        _read_report(snapshot)
    except FileNotFoundError:
        pass
    else:
        return snapshot

    files = [str(path) for path in sources]
    processed.mkdir(parents=True, exist_ok=True)
    with _staging_directory(processed) as stage:
        staged = DatasetSnapshot(stage / "snapshot", revision)
        staged.directory.mkdir()
        with _connection(memory_limit, threads, stage / "duckdb_tmp") as con:
            _validate_schema(con, files)
            expected_rows = _raw_rows(con, files)
            _deduplicate(con, files, stage, staged.directory)
            con.read_parquet(staged.parquet_files).create_view("artikel")
            report = _measure(con)

        if report["raw_rows"] != expected_rows:
            raise ValueError("Jumlah baris yang diproses berbeda dari metadata Parquet sumber.")
        report.update(
            revision=revision,
            file_count=len(files),
            source_bytes=sum(path.stat().st_size for path in sources),
            schema=SCHEMA,
            parquet_files=[Path(path).name for path in staged.parquet_files],
        )
        if _source_revision(raw, discover_parquet(raw)) != revision:
            raise RuntimeError("Sumber berubah selama preprocessing. Jalankan pipeline kembali.")
        with staged.report_path.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
        try:
            staged.directory.rename(snapshot.directory)
        except OSError as exc:
            # Another process published the same revision first.
            try:
                _read_report(snapshot)
            except FileNotFoundError:
                raise exc from None
    return snapshot


def validate_dataset(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    *,
    memory_limit: str = "768MB",
    threads: int = 2,
) -> dict:
    """Hitung ulang metrik hasil dan cocokkan jumlah baris dengan sumber dan laporan."""
    raw = Path(raw_dir).resolve()
    snapshot = get_snapshot(raw, processed_dir)
    report = _read_report(snapshot)
    files = discover_parquet(raw)
    with koneksi_dataset(snapshot, memory_limit=memory_limit, threads=threads) as con:
        source_rows = _raw_rows(con, [str(path) for path in files])
        measured = _measure(con)
    if len(files) != report["file_count"] or source_rows != measured["raw_rows"]:
        raise ValueError("Jumlah file atau baris sumber berbeda dari hasil preprocessing.")
    if any(report[key] != value for key, value in measured.items()):
        raise ValueError("Hasil penghitungan ulang berbeda dari validation.json.")
    if _source_revision(raw, discover_parquet(raw)) != snapshot.revision:
        raise RuntimeError("Sumber berubah selama validasi. Jalankan pipeline kembali.")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--memory-limit", default="768MB", help="Batas memori DuckDB, misalnya 768MB.")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--validate", action="store_true", help="Hitung ulang metrik snapshot yang tersedia.")
    args = parser.parse_args()
    directories = (args.raw_dir, args.processed_dir)
    settings = {"memory_limit": args.memory_limit, "threads": args.threads}
    try:
        if args.validate:
            report = validate_dataset(*directories, **settings)
        else:
            report = _read_report(prepare_dataset(*directories, **settings))
    except PermissionError as exc:
        if getattr(exc, "winerror", None) in (32, 33):
            hint = "Tutup proses yang mengunci file tersebut, lalu jalankan kembali."
        else:
            hint = "Periksa izin akun pada file tersebut dan pewarisan izin dari folder induknya."
        parser.exit(1, f"Pipeline: {exc}\n{hint}\n")
    except (OSError, ValueError, RuntimeError, duckdb.Error) as exc:
        parser.exit(1, f"Pipeline: {exc}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
