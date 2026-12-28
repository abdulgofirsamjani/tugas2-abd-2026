# IndoNews Analytics

Produk data Tugas 2 Analisis Big Data untuk mengeksplorasi tren pemberitaan digital Indonesia. Dataset *Indonesian News AZ* berisi artikel, tanggal publikasi, judul, dan URL. IndoNews Analytics membantu mahasiswa, peneliti, dan pengamat media membandingkan volume berita antarwaktu dan antarsumber, menelusuri artikel, serta memeriksa kualitas metadata. Jumlah artikel menunjukkan intensitas publikasi dalam korpus ini, bukan besarnya suatu peristiwa atau opini masyarakat.

## Informasi Umum

| Parameter | Keterangan |
|-----------|------------|
| **Tipe Tugas** | Kelompok 2–3 mahasiswa |
| **Mata Kuliah** | Analisis Big Data |
| **Sumber Data** | Indonesian News AZ |
| **Platform Kode** | GitHub |
| **Platform Dataset** | Hugging Face Datasets |
| **Platform Dashboard** | Streamlit Community Cloud |
| **Bobot Tugas** | 30% dari nilai akhir mata kuliah (Sub-CPMK 3 dan 4) |
| **Deadline Final** | Minggu 14 |

## Tahapan Milestone Pengerjaan

| Fase | Deliverable Utama |
|------|-------------------|
| **Phase 1: Pitch dan Architecture** | Proposal topik, identitas kelompok, dan arsitektur data |
| **Phase 2: Data Pipeline dan Query Engine** | Integrasi DuckDB/Polars, pipeline data, caching, dan pengujian backend |
| **Phase 3: Streamlit UI dan Deployment** | Dashboard interaktif, pengujian widget/chart, dan deployment publik |
| **Final Release dan Presentasi** | Dokumentasi akhir, video presentasi 3–4 menit, dan rilis proyek setelah seluruh syarat terpenuhi |

## Tautan Produk Data

- **Live Dashboard:** https://indonews-analytics.streamlit.app
- **Dataset Hugging Face:** https://huggingface.co/datasets/bigoooo/indonesian-news-processed
- **Video presentasi:** belum tersedia; tautan akan ditambahkan setelah video 3–4 menit selesai dan dapat diakses.

## Anggota Kelompok dan Peran

Identitas lengkap ada di [`identitas.md`](identitas.md). Pembagian peran dikonfirmasi oleh tim dan didukung oleh riwayat kontribusi.

| Nama | Peran | Bukti kerja utama |
|------|------------------------------|------------------|
| Abdul Gofir Samjani | Aplikasi Frontend; merangkap Repo & Deploy Maintainer | Dashboard Phase 3, arsitektur, dokumentasi, konfigurasi deployment dan CI |
| Fakhri Ziddan Akbar | Data Backend | Pipeline dan validasi Phase 2, kueri, cache, serta test backend |

## Prasyarat dan Menjalankan Dashboard

### Menjalankan secara lokal

```bash
python -m venv .venv
# Aktifkan .venv sesuai shell, lalu:
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Dashboard tersedia di `http://localhost:8501`. Tanpa sumber data lokal, atur `INDONEWS_DATA_SOURCE` ke URL Parquet publik di bawah melalui environment atau pengaturan aplikasi. Alternatifnya, tempatkan berkas Parquet sumber di `data/raw/` beserta subfoldernya (lihat [`data/README.md`](data/README.md)).

```text
hf://datasets/bigoooo/indonesian-news-processed/indonesian_news_dashboard.parquet
```

### Menjalankan dengan Docker

```bash
docker build -t indonews-analytics:local .
docker run --rm -p 8501:8501 -e INDONEWS_DATA_SOURCE=hf://datasets/bigoooo/indonesian-news-processed/indonesian_news_dashboard.parquet indonews-analytics:local
```

Docker digunakan sebagai bukti reprodusibilitas lokal. Deployment publik utama menggunakan Streamlit Community Cloud.

## Struktur Folder Repositori

```text
.
├── .github/
│   ├── scripts/bangunkan_app.py
│   └── workflows/
│       ├── lint_check.yml
│       └── jaga_app_aktif.yml
├── data/
│   ├── README.md
│   ├── export_hf_dataset.py
│   ├── export_dashboard_snapshot.py
│   └── forecasting/           # Artefak eksperimen offline lokal
├── docs/
│   ├── architecture.md
│   ├── forecasting.md
│   └── tutorial_deploy.md
├── scripts/
│   └── forecast_news_volume.py
├── src/
│   ├── news_analytics.py
│   ├── phase3_adapter.py
│   ├── queries.py
│   └── utils.py
├── tests/
│   ├── test_backend.py
│   ├── test_news_analytics.py
│   ├── test_forecasting.py
│   ├── test_forecast_ui.py
│   └── test_query_cache_integration.py
├── .dockerignore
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

## Studi Kasus, Pipeline, dan Teknologi

Pertanyaan analisisnya: kapan volume berita memuncak, sumber mana yang paling banyak tercatat, bagaimana panjang artikel bervariasi, dan berapa banyak artikel yang tidak dapat dimasukkan ke analisis waktu? Data sumber adalah [Indonesian News AZ](https://huggingface.co/datasets/esteler-ai/idn-news-az) berlisensi CC BY 4.0. Dashboard menghitung agregasi dan menampilkan artikel; pelatihan serta evaluasi forecasting ML dilakukan offline, sedangkan dashboard hanya membaca hasilnya. Proyek ini tidak mengklaim model sentimen atau klasifikasi.

Alur data: **441 Parquet mentah → validasi skema dan tanggal → deduplikasi baris identik dengan DuckDB → Parquet lengkap → snapshot ringan → Hugging Face Datasets → dashboard Streamlit**. DuckDB menjalankan kueri dan agregasi, Polars membantu transformasi serta analisis kata pada sampel terbatas, Plotly menampilkan grafik interaktif, dan Streamlit menyediakan filter serta cache. Pipeline dan metrik validasi dijelaskan di [`data/README.md`](data/README.md); rancangan serta implementasinya ada di [`docs/architecture.md`](docs/architecture.md).

Studi analitik lanjutan offline membandingkan persistence, seasonal naive 7 hari, dan Random Forest untuk volume artikel harian. **Seasonal naive** memberi MAE test 306,21 dan R² 0,6521, sedangkan Random Forest memberi MAE 1.054,06 dan R² −0,7626. Metode dipilih memakai validation, bukan test. Metode, split, metrik lengkap, dan batas prediksi dijelaskan di [`docs/forecasting.md`](docs/forecasting.md). Segmen Forecasting pada halaman Analisis hanya membaca artefak prediksi yang sudah dihitung offline.

## Implementasi Dashboard

Modul Phase 2 seperti `src/queries.py`, `src/cache.py`, `src/pipeline.py`,
dan `src/utils.py` tetap dipertahankan. Tren harian, bulanan, dan tahunan pada
dashboard memakai `query_agregasi_temporal` dari `src/queries.py` melalui view
berita yang disiapkan `src/phase3_adapter.py`; tren mingguan memakai kueri
khusus Phase 3. Cache dashboard memakai `st.cache_data` untuk hasil kecil,
sementara koneksi DuckDB dibuat per kueri agar aman saat beberapa sesi aktif.
Logika khusus dataset berita berada di `src/news_analytics.py`.

## Fitur Dashboard

- **Beranda:** hero dashboard, pencarian topik, ringkasan data, dan navigasi utama.
- **Ringkasan:** jumlah artikel, URL unik, rata-rata panjang isi, periode tersibuk, tren temporal, dan domain sumber teratas.
- **Analisis:** tren artikel, distribusi panjang judul/isi, kata populer, dan sumber berita.
- **Forecasting pada Analisis:** grafik aktual vs tiga metode, metrik validation/test, periode train/validation/test, dan penjelasan prediksi satu hari ke depan dari artefak offline.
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

Tim menyatakan dosen telah mengizinkan penggunaan dataset IndoNews. Tanggal,
media, dan bukti konfirmasi belum dicatat; pernyataan ini bukan kutipan atau
bukti tertulis dari dosen. Izin penggunaan tidak mengubah keterbatasan metadata
kategori/wilayah dan tanggal yang dijelaskan di atas.

Pada sumber raw/processed, analisis kata menggunakan sampel deterministik
maksimal 10.000 artikel terfilter agar penggunaan memori tetap terkendali.
Pada snapshot ringan, peringkat kata berasal dari agregat global offline dan
tidak berubah mengikuti filter dashboard; kolom `text` tidak tersedia di snapshot.

## Dataset Hugging Face dan Snapshot Dashboard

Dataset IndoNews dipublikasikan di:

https://huggingface.co/datasets/bigoooo/indonesian-news-processed

Repository Hugging Face tersebut memuat dua file Parquet yang berasal dari
dataset dan jumlah baris yang sama:

| File | Fungsi |
|---|---|
| `indonesian_news_processed.parquet` | Dataset lengkap hasil deduplikasi dengan 1.041.398 baris; empat kolom sumber `date`, `link`, `title`, `text` serta kolom hasil olahan `tanggal`, `panjang_judul`, `panjang_isi`, `salinan`. |
| `indonesian_news_dashboard.parquet` | Snapshot ringan untuk deployment dengan 1.041.398 baris dan kolom `date`, `link`, `title`, `title_chars`, `body_chars`, serta `domain`. |

### Alasan terdapat dua file Parquet

Dataset lengkap dan snapshot dashboard memiliki fungsi yang berbeda:

- `indonesian_news_processed.parquet` digunakan sebagai sumber utama, bukti skala data, reproducibility, dan analisis lanjutan.
- `indonesian_news_dashboard.parquet` digunakan sebagai sumber operasional dashboard publik agar startup tidak melebihi batas memori Streamlit Cloud.

Dataset lengkap berukuran **839.249.174 byte (839,25 MB)**, sedangkan snapshot
dashboard berukuran **69.476.947 byte (69,48 MB, sekitar 69,5 MB)**. Selisih ukuran
sekitar **91,72%** berasal terutama dari tidak dimuatnya isi artikel (`text`)
pada snapshot ringan; kedua berkas tetap berisi 1.041.398 baris.

Snapshot dashboard dibuat langsung dari dataset lengkap menggunakan DuckDB.
Snapshot tetap memiliki 1.041.398 baris, tetapi tidak memuat kolom `text` saat startup.
Kolom `title_chars`, `body_chars`, dan `domain` sudah dihitung sebelumnya saat
proses pembuatan snapshot.

Pemisahan ini dilakukan karena Streamlit Cloud memiliki batas memori. Jika
dashboard membaca file lengkap dan melakukan agregasi berat saat startup,
aplikasi dapat mengalami `Out of Memory`. Snapshot ringan membuat dashboard
lebih stabil dan hemat memori.

Metadata validasi disimpan dalam:

- `data/processed/validation.json` (hasil pipeline lokal)
- `data/processed/validation_dashboard.json` (metadata snapshot yang terlacak Git)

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

melalui variabel konfigurasi aplikasi:

```toml
INDONEWS_DATA_SOURCE = "hf://datasets/bigoooo/indonesian-news-processed/indonesian_news_dashboard.parquet"
```

URL dataset publik bukan token. Jika nantinya memakai token, simpan di Secrets,
bukan di repo. Dataset besar tidak disimpan di GitHub; Parquet diabaikan oleh
`.gitignore`.

## Pengujian

Tes backend dan integrasi dashboard menggunakan fixture Parquet kecil dan dapat dijalankan tanpa dataset penuh:

```bash
python -m pytest -q
python -m ruff check src scripts tests app.py --select=E9,F63,F7,F82
python -m compileall src scripts tests app.py
```

Pengujian lokal pada Python 3.13.7 dan DuckDB 1.5.0 menghasilkan **52 test lulus dan 8 subtest lulus**. AppTest memeriksa lima halaman, seluruh segmen Analisis, filter, pagination, dan isi CSV. Test backend tetap memeriksa deduplikasi. CI GitHub Actions memakai Python 3.12; hasil workflow pada branch dan PR harus diperiksa terpisah.

### Validasi Docker lokal

Menurut hasil pengujian manual tim, Docker 29.8.1 berhasil membangun image `indonews-analytics:local` dengan konteks **345,90 KB** dan penggunaan disk image **1,98 GB**. Container `indonews-test-6e` berstatus healthy; dashboard di `localhost:8502` membaca **1.041.398 artikel** dan menampilkan Forecasting dengan metrik sesuai artefak offline. Python di container adalah **3.12.16**. Pengujian di container menghasilkan **51 passed, 1 skipped, 8 subtests passed**; satu test ACL Windows tidak berlaku pada Linux. Ruff dan compileall lulus. `.dockerignore` mengecualikan dataset besar, environment lokal, cache, dan secret; metadata validasi serta artefak forecasting ringan tetap masuk image. Ini adalah validasi lokal, bukan hasil GitHub Actions atau deployment publik.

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

Angka berikut berasal dari `data/processed/validation.json`, `validation_dashboard.json`, dan agregasi DuckDB atas `indonesian_news_dashboard.parquet` lokal. Persentase dihitung dari penyebut yang disebutkan pada tiap butir.

1. **Deduplikasi:** dari 1.149.789 artikel mentah, 108.391 baris identik dihapus (9,43% data awal). Hasilnya 1.041.398 artikel unik menurut empat kolom sumber; ini mencegah hitungan ganda pada analisis hasil olahan.
2. **Cakupan waktu:** 939.995 artikel hasil deduplikasi (90,26%) memiliki tanggal valid; 101.403 (9,74%) tidak valid. Kelompok kedua tetap berguna untuk hitungan non-temporal tetapi tidak masuk grafik waktu.
3. **Puncak bulanan:** Agustus 2023 berisi 118.224 artikel bertanggal valid, atau 12,58% dari 939.995 artikel bertanggal valid. Lonjakan volume ini tidak menjelaskan penyebabnya tanpa analisis isi tambahan.
4. **Konsentrasi tahun:** 806.183 artikel bertanggal valid berasal dari 2023 (85,76% dari semua artikel bertanggal valid). Tahun 2020–2021 tidak memiliki artikel bertanggal valid dalam korpus ini, sehingga perbandingan lintas tahun perlu hati-hati.
5. **Sumber teratas:** domain `tribunnews.com` tercatat pada 107.817 artikel (10,35% dari 1.041.398 baris). Domain menunjukkan asal URL, bukan kategori topik atau wilayah liputan.
6. **Kepadatan teks:** rata-rata panjang isi pada hasil olahan adalah 2.343,8 karakter per artikel. Snapshot dashboard menyimpan ukuran ini sebagai `body_chars` tanpa membawa seluruh isi artikel ke memori saat startup.

## Etika Data dan UU PDP

Dataset berisi metadata dan teks berita publik. Dashboard tidak menambahkan
data pribadi baru, tidak melakukan identifikasi individu, dan tidak menampilkan
informasi sensitif di luar isi dataset sumber.

Risiko yang mungkin muncul adalah nama individu atau informasi pribadi di dalam
teks berita. Tim memakai sumber berlisensi, memberi atribusi, mengutamakan
agregat, menghindari profiling individu, dan tidak memakai hasil analisis untuk
keputusan otomatis tentang seseorang. Tautan artikel menuju sumber aslinya;
pengguna tetap perlu memeriksa konteks dan ketentuan sumber. Praktik ini
menjadi bagian dari perhatian tim terhadap [UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi](https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022).

## Keterbatasan Analisis

- Dataset tidak mempunyai kolom kategori atau wilayah yang terverifikasi. Domain diekstrak dari URL untuk membandingkan sumber; domain tidak dapat dianggap sebagai wilayah ataupun topik artikel.
- Data berhenti pada 1 Oktober 2023. Hasilnya menggambarkan korpus yang tersedia, bukan seluruh pemberitaan Indonesia atau kondisi terkini.
- Tanggal tidak valid dikeluarkan dari agregasi waktu; tidak adanya data valid pada 2020–2021 tidak membuktikan tidak ada berita pada tahun tersebut.
- Pada sumber raw/processed, analisis kata memakai sampel deterministik maksimal 10.000 artikel terfilter. Pada snapshot, peringkat berasal dari agregat global offline yang tidak mengikuti filter. Frekuensinya tidak boleh dibaca sebagai frekuensi seluruh korpus.
- Snapshot ringan 69,48 MB tidak memuat kolom `text`; analisis isi memerlukan Parquet lengkap 839,25 MB dan sumber data yang sesuai.

## Deployment, CI/CD, dan Video

GitHub Actions pada `.github/workflows/lint_check.yml` menjalankan compile, lint, pytest, dan pemeriksaan dokumen pada Python 3.12. Streamlit Community Cloud membaca branch `main` dan Parquet publik dari Hugging Face Datasets. Workflow `jaga_app_aktif.yml` disiapkan untuk mengunjungi aplikasi setiap enam jam jika repository variable `STREAMLIT_URL` telah diisi; pemasangan variabel dan keberhasilan workflow perlu diverifikasi di GitHub. Dockerfile dipakai untuk menjalankan aplikasi secara lokal. Langkah pengaturan repo, deployment, dan pengujian lengkap ada di [`docs/tutorial_deploy.md`](docs/tutorial_deploy.md).

Video presentasi akhir harus berdurasi **3–4 menit**, memperlihatkan dan memperdengarkan setiap anggota menjelaskan kontribusinya, serta mendemonstrasikan dashboard dari URL publik dengan angka dan makna insight. Tautannya ditambahkan pada bagian Tautan Produk Data setelah tersedia. Rilis `v1.0` dan status CI baru dicatat setelah benar-benar terverifikasi.
