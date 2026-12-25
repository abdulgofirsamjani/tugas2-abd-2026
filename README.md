---
title: IndoNews Analytics
emoji: 📰
colorFrom: blue
colorTo: teal
sdk: docker
app_port: 8501
pinned: false
---

> **Catatan:** Blok YAML di atas adalah konfigurasi Hugging Face Spaces dengan Docker dan port 8501. Biarkan di baris paling atas apabila repository juga digunakan sebagai staging Space.

# Tugas 2: Data Product — Dashboard Analitik Interaktif

Dashboard analitik berita digital Indonesia berbasis Streamlit, DuckDB, Polars, Plotly, dan Parquet.

## Informasi Umum

| Parameter | Keterangan |
|-----------|------------|
| **Tipe Tugas** | Kelompok 2–3 mahasiswa |
| **Mata Kuliah** | Analisis Big Data |
| **Sumber Data** | Indonesian News AZ |
| **Platform Kode** | GitHub |
| **Platform Dataset** | Hugging Face Datasets |
| **Platform Dashboard** | Streamlit Community Cloud |
| **Bobot Penilaian** | 35% dari nilai akhir |
| **Deadline Final** | Minggu 14 |

## Tahapan Milestone Pengerjaan

| Fase | Deliverable Utama |
|------|-------------------|
| **Phase 1: Pitch dan Architecture** | Proposal topik, identitas kelompok, dan arsitektur data |
| **Phase 2: Data Pipeline dan Query Engine** | Integrasi DuckDB/Polars, pipeline data, caching, dan pengujian backend |
| **Phase 3: Streamlit UI dan Deployment** | Dashboard interaktif, pengujian widget/chart, dan deployment publik |
| **Final Release dan Presentasi** | Dashboard production, README, video demo, dan release proyek |

## Tautan Produk Data

- **Live Dashboard:** https://indonews-analytics.streamlit.app
- **Dataset Hugging Face:** https://huggingface.co/datasets/bigoooo/indonesian-news-processed
- **Video Demo:** `[isi setelah video selesai]`

## Anggota Kelompok dan Peran

Identitas lengkap anggota dicantumkan di `identitas.md`.

| No | Nama | Peran / Kontribusi Utama |
|:--:|------|--------------------------|
| 1 | [Nama Mahasiswa 1] | Lead Architect / Data Pipeline |
| 2 | [Nama Mahasiswa 2] | Backend Query / DuckDB Engine |
| 3 | [Nama Mahasiswa 3] | Frontend Streamlit / Visualisasi |

## Prasyarat dan Menjalankan Dashboard

### Menjalankan secara lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

Dashboard dapat diakses melalui:

```text
http://localhost:8501
```

### Menjalankan dengan Docker

```bash
docker build -t bigdata-dashboard .
docker run -p 8501:8501 bigdata-dashboard
```

Docker digunakan sebagai bukti reprodusibilitas lokal. Deployment publik utama menggunakan Streamlit Community Cloud.

## Struktur Folder Repositori

```text
.
├── .github/
│   └── workflows/
│       └── lint_check.yml
├── data/
│   ├── README.md
│   ├── export_hf_dataset.py
│   └── export_dashboard_snapshot.py
├── docs/
│   └── architecture.md
├── src/
│   ├── news_analytics.py
│   ├── phase3_adapter.py
│   ├── queries.py
│   └── utils.py
├── tests/
│   ├── test_backend.py
│   └── test_news_analytics.py
├── app.py
├── Dockerfile
├── identitas.md
├── requirements.txt
└── README.md
```

## Pernyataan Penggunaan AI

- **Apakah menggunakan AI?** Ya.
- **Alat yang digunakan:** ChatGPT, Codex, dan Claude.
- **Komponen yang dibantu AI:** penyusunan query, debugging, desain antarmuka, dokumentasi, pengujian, dan persiapan deployment.
- **Komitmen tim:** seluruh anggota memahami kode yang diserahkan dan bertanggung jawab atas integritas serta fungsionalitas aplikasi.

# Implementasi Phase 3 — IndoNews Analytics

Dashboard IndoNews Analytics membaca data berita dengan DuckDB dan menggunakan
Polars untuk analisis kata serta Plotly untuk visualisasi interaktif.

Modul Phase 2 seperti `src/queries.py`, `src/cache.py`, `src/pipeline.py`,
dan `src/utils.py` tetap dipertahankan. Logika khusus dataset berita berada di
`src/news_analytics.py` dan `src/phase3_adapter.py`.

## Fitur Dashboard

- **Beranda:** hero dashboard, pencarian topik, ringkasan data, dan navigasi utama.
- **Ringkasan:** jumlah artikel, URL unik, rata-rata panjang isi, periode tersibuk, tren temporal, dan domain sumber teratas.
- **Analisis:** tren artikel, distribusi panjang judul/isi, kata populer, dan sumber berita.
- **Eksplorasi:** pencarian berita, filter tanggal, tabel artikel, pagination, tautan sumber, dan ekspor CSV.
- **Kualitas Data:** jumlah baris, jumlah URL unik, jumlah file, rentang tanggal, schema, dan persentase kelengkapan data.
- **Filter:** kata kunci, pencarian judul/isi, periode tanggal, resolusi tren, analisis kata, dan jumlah artikel per halaman.

Dataset aktual memiliki kolom:

```text
date, link, title, text
```

Dataset tidak memiliki kolom kategori atau wilayah. Karena itu dashboard tidak
membuat kategori semu. Domain sumber diturunkan dari URL. Tanggal yang gagal
diparse tetap dipertahankan untuk analisis non-temporal dan dikeluarkan dari
grafik berbasis waktu.

Analisis kata menggunakan sampel deterministik maksimal 10.000 artikel terfilter
agar penggunaan memori tetap terkendali.

## Dataset Hugging Face dan Snapshot Dashboard

Dataset IndoNews dipublikasikan di:

https://huggingface.co/datasets/bigoooo/indonesian-news-processed

Repository Hugging Face tersebut memuat dua file Parquet yang berasal dari
dataset dan jumlah baris yang sama:

| File | Fungsi |
|---|---|
| `indonesian_news_processed.parquet` | Dataset lengkap hasil deduplikasi dengan 1.041.398 baris dan kolom `date`, `link`, `title`, serta `text`. |
| `indonesian_news_dashboard.parquet` | Snapshot ringan untuk deployment dengan 1.041.398 baris dan kolom `date`, `link`, `title`, `title_chars`, `body_chars`, serta `domain`. |

### Alasan terdapat dua file Parquet

Dataset lengkap dan snapshot dashboard memiliki fungsi yang berbeda:

- `indonesian_news_processed.parquet` digunakan sebagai sumber utama, bukti skala data, reproducibility, dan analisis lanjutan.
- `indonesian_news_dashboard.parquet` digunakan sebagai sumber operasional dashboard publik agar startup tidak melebihi batas memori Streamlit Cloud.

Dataset lengkap berukuran sekitar 839 MB, sedangkan snapshot dashboard
berukuran sekitar 69 MB.

Snapshot dashboard dibuat langsung dari dataset lengkap menggunakan DuckDB.
Tidak ada data dummy, baris tambahan, atau pengurangan jumlah baris. Snapshot
tetap memiliki 1.041.398 baris, tetapi tidak memuat kolom `text` saat startup.
Kolom `title_chars`, `body_chars`, dan `domain` sudah dihitung sebelumnya saat
proses pembuatan snapshot.

Pemisahan ini dilakukan karena Streamlit Cloud memiliki batas memori. Jika
dashboard membaca file lengkap dan melakukan agregasi berat saat startup,
aplikasi dapat mengalami `Out of Memory`. Snapshot ringan membuat dashboard
lebih stabil dan hemat memori.

Metadata validasi disimpan dalam:

- `validation.json`
- `validation_dashboard.json`

Aplikasi publik membaca snapshot ringan melalui konfigurasi:

```toml
INDONEWS_DATA_SOURCE = "hf://datasets/bigoooo/indonesian-news-processed/indonesian_news_dashboard.parquet"
```

Dataset lengkap tetap dipertahankan sebagai sumber utama dan bukti skala data,
sedangkan snapshot ringan digunakan untuk menjalankan dashboard publik.

## Dataset dan Eksekusi

### Eksekusi lokal

Untuk penggunaan lokal, file Parquet raw dapat ditempatkan di:

```text
data/raw/
```

atau pada subfolder di dalamnya. Adapter mencari file `.parquet` secara
rekursif dan membaca data lokal menggunakan DuckDB.

### Eksekusi publik

Pada Streamlit Community Cloud, dashboard membaca:

```text
hf://datasets/bigoooo/indonesian-news-processed/indonesian_news_dashboard.parquet
```

melalui variabel Secret:

```toml
INDONEWS_DATA_SOURCE = "hf://datasets/bigoooo/indonesian-news-processed/indonesian_news_dashboard.parquet"
```

Dataset besar tidak disimpan di GitHub karena ukurannya besar. File Parquet
diabaikan oleh `.gitignore`.

## Pengujian

Tes integrasi Phase 3 dapat dijalankan dengan:

```bash
python -m unittest discover -s tests -p test_news_analytics.py -v
```

Kompilasi modul:

```bash
python -m py_compile app.py src/news_analytics.py src/phase3_adapter.py
python -m compileall src/ui
```

Pemeriksaan whitespace:

```bash
git diff --check
```

## Hasil Verifikasi Phase 3

- Tes Phase 3 berhasil dengan 6 test lulus.
- Adapter menemukan 441 file Parquet pada dataset lokal.
- Schema raw terdiri dari `date`, `link`, `title`, dan `text`.
- Dashboard memiliki lima halaman utama.
- Snapshot dashboard memiliki 1.041.398 baris.
- Startup menggunakan metadata dari `validation_dashboard.json`.
- Kolom `text` tidak dimuat saat startup dashboard.
- Dashboard publik menggunakan snapshot Parquet ringan.
- Protected backend Phase 2 tidak diubah.

## Arsitektur Deployment

```text
Data raw lokal
      ↓
DuckDB dan proses deduplikasi
      ↓
indonesian_news_processed.parquet
      ↓
Snapshot dashboard ringan
      ↓
Hugging Face Datasets
      ↓
Streamlit Community Cloud
      ↓
Dashboard IndoNews Analytics
```

GitHub menyimpan kode aplikasi, Hugging Face menyimpan dataset Parquet, dan
Streamlit Community Cloud menjalankan dashboard publik.

## Insight Utama

1. [Isi insight berbasis angka dari dashboard]
2. [Isi insight berbasis angka dari dashboard]
3. [Isi insight berbasis angka dari dashboard]
4. [Isi insight berbasis angka dari dashboard]
5. [Isi insight berbasis angka dari dashboard]

## Etika Data dan UU PDP

Dataset berisi metadata dan teks berita publik. Dashboard tidak menambahkan
data pribadi baru, tidak melakukan identifikasi individu, dan tidak menampilkan
informasi sensitif di luar isi dataset sumber.

Risiko yang mungkin muncul adalah munculnya nama individu atau informasi pribadi
di dalam teks berita. Karena itu dashboard membatasi penggunaan data pada
analisis agregat, tidak melakukan profiling individu, dan tidak menggunakan
data untuk keputusan otomatis terhadap seseorang.

## Struktur Phase 3

```text
app.py                  # UI Streamlit dan navigasi
src/news_analytics.py   # Query berita DuckDB dan analisis kata
src/phase3_adapter.py   # Adapter sumber data raw dan Hugging Face
src/queries.py          # Query generik Phase 2
src/utils.py            # Utilitas Phase 2
data/export_hf_dataset.py
data/export_dashboard_snapshot.py
tests/                  # Tes integrasi dengan Parquet sementara
```

Rancangan dan catatan as-built Phase 3 tersedia di:

```text
docs/architecture.md
```