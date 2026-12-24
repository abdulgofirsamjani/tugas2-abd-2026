from collections import Counter
from collections.abc import Iterable
from heapq import nsmallest
from typing import Union

import polars as pl


def format_angka_ringkas(angka: Union[int, float]) -> str:
    """Memformat angka besar menjadi notasi ringkas (K, M, B).

    Args:
        angka: Nilai numerik.

    Returns:
        str: Notasi ringkas misal 1.2M, 500K.
    """
    if angka is None:
        return "0"
    abs_angka = abs(angka)
    if abs_angka >= 1_000_000_000:
        return f"{angka / 1_000_000_000:.2f} B"
    elif abs_angka >= 1_000_000:
        return f"{angka / 1_000_000:.2f} M"
    elif abs_angka >= 1_000:
        return f"{angka / 1_000:.1f} K"
    else:
        return f"{angka:.2f}"


# Daftar internal kata fungsi umum bahasa Indonesia. Negasi seperti "tidak",
# "belum", "bukan", dan "tanpa" dipertahankan agar konteks tetap terlihat.
STOPWORDS_ID = tuple("""
ada adanya adalah agar akan aku anda antara apa atau bagi bahwa bila bisa
dalam dan dapat dari dengan dia di ia ini itu jadi jika juga kamu karena ke
kembali kepada ketika kita lagi lalu maka maupun mereka oleh pada para pun
saat saja sama sampai sangat saya sebagai secara sedang sejak seperti
serta sesudah setelah setiap telah tentang terhadap tetapi untuk yaitu yang
""".split())


def tambah_fitur_artikel(frame: pl.LazyFrame) -> pl.LazyFrame:
    """Tambahkan tahun, bulan, dan panjang karakter. Tanggal bertipe Date."""
    return frame.with_columns(
        pl.col("tanggal").dt.year().alias("tahun"),
        pl.col("tanggal").dt.month().alias("bulan"),
        pl.col("title").str.len_chars().alias("panjang_judul"),
        pl.col("text").str.len_chars().alias("panjang_isi"),
    )


def normalisasi_teks(kolom: str) -> pl.Expr:
    """Huruf kecil Unicode dengan teks kosong sebagai pengganti NULL."""
    return pl.col(kolom).fill_null("").str.to_lowercase()


def tokenisasi_kata(frame: pl.LazyFrame, kolom: str) -> pl.LazyFrame:
    """Ekstrak kata Unicode dan singkirkan token angka murni serta stopword.

    Pola regex memakai kelas kategori Unicode Rust (`\\p{L}`, `\\p{M}`, `\\p{N}`)
    yang aman dijalankan di engine default maupun streaming pada Polars target.
    """
    return (
        frame.select(normalisasi_teks(kolom).str.extract_all(r"[\p{L}\p{M}\p{N}]+").alias("kata"))
        .explode("kata", empty_as_null=True)
        .filter(
            pl.col("kata").is_not_null()
            & (pl.col("kata").str.len_chars() >= 2)
            & pl.col("kata").str.contains(r"\p{L}", literal=False)
            & ~pl.col("kata").is_in(STOPWORDS_ID)
        )
    )


def frekuensi_kata(batches: Iterable[pl.LazyFrame], kolom: str, n: int = 30) -> pl.DataFrame:
    """Akumulasi jumlah kemunculan kata dari batch teks dengan Polars."""
    if n < 1:
        raise ValueError("Jumlah kata harus minimal 1.")
    total: Counter[str] = Counter()
    for batch in batches:
        counts = (
            tokenisasi_kata(batch, kolom)
            .group_by("kata")
            .agg(pl.len().alias("frekuensi"))
            .collect(engine="streaming")
        )
        total.update(dict(counts.iter_rows()))
    top = nsmallest(n, total.items(), key=lambda pair: (-pair[1], pair[0]))
    return pl.DataFrame(top, schema={"kata": pl.String, "frekuensi": pl.Int64}, orient="row")


def hitung_moving_average_polars(
    df: pl.DataFrame,
    col_name: str = "volume",
    window_size: int = 7,
    *,
    interval: str | None = None,
) -> pl.DataFrame:
    """Urutkan periode dan hitung rata-rata untuk satu jendela lengkap."""
    if window_size < 1:
        raise ValueError("Jendela moving average harus minimal 1.")
    steps = {"1 DAY": "1d", "1 MONTH": "1mo", "1 YEAR": "1y"}
    if interval is not None and interval not in steps:
        raise ValueError("Interval harus 1 DAY, 1 MONTH, atau 1 YEAR.")
    if col_name == "volume" and col_name not in df.columns and "rata_nilai" in df.columns:
        col_name = "rata_nilai"
    if "periode_waktu" in df.columns:
        df = df.sort("periode_waktu")
        if interval is not None and not df.is_empty():
            df = df.upsample("periode_waktu", every=steps[interval]).with_columns(
                pl.col(col_name).fill_null(0)
            )
    suffix = {None: "d", "1 DAY": "d", "1 MONTH": "_bulan", "1 YEAR": "_tahun"}[interval]
    return df.with_columns(
        pl.col(col_name).rolling_mean(window_size=window_size).round(2).alias(f"ma_{window_size}{suffix}")
    )


def deteksi_anomali_iqr_polars(
    df: pl.DataFrame, col_name: str = "nilai_metrik", multiplier: float = 1.5
) -> pl.DataFrame:
    """Tandai pencilan menggunakan rentang antar-kuartil."""
    q1 = df[col_name].quantile(0.25)
    q3 = df[col_name].quantile(0.75)
    if q1 is None or q3 is None:
        return df.with_columns(pl.lit(None, dtype=pl.Boolean).alias("is_outlier"))
    iqr = q3 - q1
    return df.with_columns(
        ((pl.col(col_name) < q1 - multiplier * iqr) | (pl.col(col_name) > q3 + multiplier * iqr))
        .alias("is_outlier")
    )


# --- Fungsi warisan template (tidak dipakai di pipeline inti IndoNews Analytics) ---


def format_rupiah(nilai: Union[int, float]) -> str:
    """[Warisan template] Memformat nilai numerik menjadi Rupiah Indonesia (Rp).

    Tidak digunakan oleh pipeline inti IndoNews Analytics. Dipertahankan untuk
    kompatibilitas antarmuka template awal.
    """
    if nilai is None:
        return "Rp 0"
    return f"Rp {nilai:,.0f}".replace(",", ".")


def load_parquet_aman(filepath_glob: str) -> pl.DataFrame:
    """[Warisan template] Membaca file Parquet memakai Polars lazy scan.

    Tidak digunakan oleh pipeline inti IndoNews Analytics (pembacaan snapshot
    menggunakan `src.pipeline.koneksi_dataset` dan DuckDB). Dipertahankan untuk
    kompatibilitas antarmuka template awal.
    """
    return pl.scan_parquet(filepath_glob).collect()
