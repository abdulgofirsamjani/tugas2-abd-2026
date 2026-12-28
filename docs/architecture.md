# Dokumen Arsitektur & Pitch Proposal Produk Data (Phase 1)

**Mata Kuliah:** Analisis Big Data  
**Target Check-in:** Pertemuan 10 (Diumumkan Pertemuan 8, repositori dibagikan Pertemuan 9)  
**Nama Tim:** KRS28BJZ  
**Topik / Judul Produk Data:** IndoNews Analytics — Dashboard Analitik Interaktif untuk Eksplorasi Tren Pemberitaan Digital Indonesia

---

## 1. Problem Statement & Sasaran Pengguna (The Pitch)

### 1.1 Latar Belakang Masalah

Perkembangan teknologi informasi dan media digital menghasilkan jumlah artikel berita yang sangat besar setiap harinya. Data tersebut menyimpan berbagai informasi yang dapat dimanfaatkan untuk mengetahui perkembangan isu, tren pemberitaan, serta pola penyebaran informasi di Indonesia.

Namun, besarnya volume data menyebabkan proses eksplorasi dan analisis secara manual menjadi kurang efisien. Pengguna membutuhkan sistem yang mampu mengolah data berukuran besar dan menyajikan hasil analisis secara interaktif, informatif, serta mudah dipahami.

Oleh karena itu, dikembangkan IndoNews Analytics, sebuah produk data berupa dashboard analitik interaktif yang memanfaatkan dataset Indonesian News AZ. Dashboard ini dirancang untuk membantu pengguna melakukan eksplorasi tren pemberitaan berdasarkan waktu, frekuensi kata kunci, dan karakteristik artikel berita.

Sistem menggunakan DuckDB sebagai mesin kueri analitik, Polars untuk transformasi terbatas, serta Streamlit dan Plotly sebagai antarmuka dan visualisasi. Dataset olahan dipublikasikan di Hugging Face Datasets; dashboard publik memakai Streamlit Community Cloud. Dockerfile mendukung pengujian lokal.

### 1.2 Target Pengguna (Target Audience)

Target pengguna utama IndoNews Analytics meliputi:

- Mahasiswa dan peneliti yang membutuhkan data pemberitaan untuk kegiatan penelitian dan eksplorasi informasi.
- Analis data yang ingin mengetahui pola dan perkembangan pemberitaan digital.
- Pengamat media yang ingin memahami tren pemberitaan berdasarkan periode waktu dan kata kunci tertentu.
- Masyarakat umum yang ingin mengeksplorasi informasi pemberitaan digital Indonesia secara interaktif.

### 1.3 Nilai Tambah & Wawasan Utama

Melalui dashboard IndoNews Analytics, pengguna dapat memperoleh wawasan sebagai berikut:

- Mengetahui perkembangan jumlah artikel berita berdasarkan tahun, bulan, dan tanggal.
- Mengidentifikasi periode dengan jumlah pemberitaan tertinggi.
- Mengetahui kata kunci yang sering muncul dalam judul maupun isi berita.
- Membandingkan intensitas pemberitaan antarperiode.
- Mengetahui distribusi panjang judul dan isi artikel berita.
- Melakukan pencarian artikel berdasarkan kata kunci dan rentang waktu tertentu.
- Mengunduh ringkasan hasil eksplorasi data dalam format CSV.

Dashboard ini diharapkan dapat mempermudah proses analisis dataset berita berukuran besar tanpa mengharuskan pengguna melakukan pengolahan data secara manual.

---

## 2. Sumber Dataset & Skala Data

| Parameter | Keterangan |
|-----------|------------|
| **Nama Dataset** | Indonesian News AZ |
| **Sumber Resmi** | https://huggingface.co/datasets/esteler-ai/idn-news-az |
| **Format Awal** | Parquet |
| **Ukuran Data** | Sekitar 1,56 GB |
| **Jumlah File** | 441 file Parquet |
| **Jumlah Baris Awal** | 1.149.789 baris |
| **Jumlah Kolom** | 4 kolom |
| **Jumlah Baris Setelah Deduplikasi** | 1.041.398 baris |
| **Dimensi Waktu / Temporal** | 2019–2023 (terkonfirmasi Phase 2: 10 Mei 2019 – 1 Oktober 2023; tidak ada artikel bertanggal valid pada 2020–2021) |
| **Fitur / Kolom Kunci** | date, link, title, text |

### 2.1 Deskripsi Kolom Dataset

| Nama Kolom | Tipe Data Awal | Keterangan |
|------------|----------------|------------|
| date | VARCHAR | Tanggal publikasi artikel berita |
| link | VARCHAR | Tautan atau URL artikel berita |
| title | VARCHAR | Judul artikel berita |
| text | VARCHAR | Isi lengkap artikel berita |

### 2.2 Hasil Pemeriksaan Awal Dataset

Dataset yang digunakan merupakan dataset yang telah digunakan pada Tugas 1 mata kuliah Analisis Big Data. Pemeriksaan awal dilakukan kembali menggunakan DuckDB untuk memastikan kelayakan dataset dalam pengembangan produk data.

| Parameter Pemeriksaan | Hasil |
|-----------------------|-------|
| Total baris data mentah | 1.149.789 |
| Jumlah file Parquet | 441 |
| Tanggal NULL atau teks kosong | 0 |
| Judul NULL atau teks kosong | 0 |
| Isi berita NULL atau teks kosong | 0 |
| Jumlah URL unik | 1.029.485 |
| Jumlah grup URL berulang | 9.017 |
| Kelebihan baris identik berdasarkan seluruh kolom | 108.391 |
| Jumlah baris unik berdasarkan seluruh kolom | 1.041.398 |
| Tanggal tidak valid (NaT) pada data mentah | 101.421 |

Berdasarkan hasil pemeriksaan tersebut, dataset memenuhi persyaratan skala data karena memiliki lebih dari satu juta baris.

Baris yang identik pada seluruh kolom akan ditangani melalui proses deduplikasi. Sementara itu, artikel dengan tanggal tidak valid akan tetap dipertahankan untuk analisis non-temporal, tetapi tidak disertakan dalam visualisasi berdasarkan waktu.

Dataset mentah akan tetap dipertahankan tanpa perubahan.

---

## 3. Diagram Arsitektur Data & Aliran Informasi

Arsitektur sistem IndoNews Analytics dirancang untuk mengolah dataset berukuran besar secara efisien, mulai dari pembacaan dataset mentah hingga penyajian hasil analisis melalui dashboard interaktif.

```mermaid
flowchart TD
    A["Dataset Indonesian News AZ<br/>441 File Parquet<br/>1.149.789 Baris"]
    B["DuckDB<br/>Validasi dan deduplikasi"]
    C["Parquet lengkap<br/>1.041.398 baris, 839,25 MB"]
    D["Snapshot dashboard<br/>1.041.398 baris, 69,48 MB"]
    E["Hugging Face Datasets"]
    F["DuckDB dan Polars<br/>Agregasi dan sampel kata"]
    G["Streamlit cache, filter, tabel<br/>dan grafik Plotly"]
    H["Streamlit Community Cloud"]
    I["Pengguna"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    G -->|Parameter filter| F
```

### Penjelasan Aliran Data

1. Dataset Indonesian News AZ dalam format Parquet digunakan sebagai sumber data utama.
2. Pipeline DuckDB memvalidasi skema dan tanggal, lalu menghapus baris yang identik pada empat kolom sumber.
3. Parquet lengkap digunakan sebagai arsip hasil olahan; snapshot tanpa kolom isi (`text`) disiapkan untuk startup dashboard.
4. Kedua hasil dipublikasikan di Hugging Face Datasets. Dashboard publik membaca snapshot melalui `hf://`.
5. DuckDB menghitung agregasi dan Polars membantu analisis kata pada sampel terbatas; Streamlit menyimpan hasil sementara di cache.
6. Streamlit dan Plotly menampilkan filter, KPI, tabel artikel, dan grafik di Streamlit Community Cloud.
7. Dockerfile tersedia untuk menjalankan aplikasi secara lokal, bukan mekanisme deploy publik.

---

## 4. Rencana Pemrosesan Data & Strategi Caching

### 4.1 Peran DuckDB (SQL Engine)

DuckDB digunakan sebagai mesin kueri analitik utama untuk membaca dan melakukan pengolahan dataset Indonesian News AZ.

Operasi yang direncanakan meliputi:

- Membaca 441 file Parquet menggunakan fungsi `read_parquet()`.
- Melakukan pemeriksaan struktur dan tipe data.
- Melakukan pemeriksaan nilai kosong dan tanggal tidak valid.
- Melakukan deduplikasi berdasarkan kombinasi kolom `date`, `link`, `title`, dan `text`.
- Mengonversi kolom tanggal menggunakan fungsi `TRY_CAST()`.
- Melakukan filtering berdasarkan tahun, bulan, rentang tanggal, dan kata kunci.
- Menghitung jumlah artikel berdasarkan periode waktu.
- Menghitung jumlah URL unik.
- Menghitung rata-rata panjang judul dan isi artikel.
- Melakukan agregasi data untuk kebutuhan visualisasi.
- Membatasi jumlah artikel yang ditampilkan pada tabel menggunakan fungsi `LIMIT`.

DuckDB dipilih karena mampu menjalankan kueri analitik secara langsung terhadap file Parquet serta mendukung pemrosesan data berukuran besar secara efisien.

### 4.2 Peran Polars (Transformasi Data)

Polars digunakan untuk melakukan transformasi lanjutan terhadap data dan hasil kueri DuckDB.

Operasi yang direncanakan meliputi:

- Melakukan transformasi data menggunakan pendekatan LazyFrame.
- Menghasilkan fitur tahun dan bulan berdasarkan tanggal yang valid.
- Membuat fitur tambahan berupa panjang judul berita.
- Membuat fitur tambahan berupa panjang isi artikel.
- Melakukan normalisasi teks menjadi huruf kecil.
- Melakukan tokenisasi dan penyaringan kata umum atau stopwords untuk analisis frekuensi kata.
- Menghitung frekuensi kemunculan kata kunci.
- Menghitung moving average jumlah berita untuk analisis tren pemberitaan.
- Melakukan pengurutan dan penyusunan hasil agregasi.
- Menyiapkan data terstruktur untuk kebutuhan visualisasi Plotly.

Pemanfaatan Polars LazyFrame bertujuan mendukung transformasi data yang efisien serta mengurangi penggunaan memori selama proses pengolahan.

### 4.3 Strategi Optimasi Memori & Caching Streamlit

Untuk menjaga performa dashboard, strategi optimasi yang direncanakan meliputi:

- Menggunakan format Parquet sebagai format penyimpanan utama karena mendukung pembacaan data secara efisien.
- Melakukan kueri secara langsung menggunakan DuckDB.
- Menjalankan proses deduplikasi pada tahap persiapan data agar tidak dilakukan berulang kali setiap pengguna mengubah filter.
- Menggunakan teknik column projection untuk membaca kolom yang diperlukan saja.
- Menggunakan filtering sedini mungkin untuk mengurangi jumlah data yang diproses.
- Memanfaatkan Polars LazyFrame untuk transformasi data.
- Menggunakan decorator `@st.cache_data` pada fungsi kueri dan agregasi yang membutuhkan waktu pemrosesan relatif lama.
- Menjadikan parameter filter sebagai bagian dari cache key agar hasil kueri sesuai dengan pilihan pengguna.
- Menghindari penyimpanan seluruh dataset mentah ke dalam Streamlit session state.
- Membatasi jumlah baris yang ditampilkan pada tabel dashboard.
- Mengirimkan hasil agregasi ke antarmuka, bukan seluruh dataset mentah.
- Membatasi penggunaan memori DuckDB dan memanfaatkan penyimpanan sementara apabila diperlukan.

Strategi tersebut membantu aplikasi beroperasi dalam batas sumber daya Streamlit Community Cloud; dashboard publik menggunakan snapshot ringan.

---

## 5. Rencana Tampilan Dashboard (Wireframe & Fitur UI)

### 5.1 Header & Key Metrics KPI

Dashboard IndoNews Analytics akan menampilkan empat kartu metrik utama:

1. Total Artikel Berita: jumlah artikel berdasarkan hasil filter.
2. Total URL Unik: jumlah tautan artikel yang berbeda.
3. Rata-rata Panjang Artikel: rata-rata jumlah karakter pada isi artikel berita.
4. Periode Pemberitaan Tertinggi: periode dengan jumlah artikel terbanyak.

### 5.2 Filter Interaktif (Sidebar)

Dashboard menyediakan beberapa filter yang dapat digunakan pengguna:

- Pemilihan tahun pemberitaan.
- Pemilihan rentang tanggal.
- Pencarian artikel berdasarkan kata kunci.
- Pemilihan kolom teks yang dianalisis, yaitu judul atau isi berita.
- Opsi penyertaan artikel dengan tanggal tidak valid untuk analisis non-temporal.
- Pemilihan jumlah artikel yang ditampilkan pada tabel.
- Tombol reset filter.

### 5.3 Panel Visualisasi Utama

#### Tab 1 — Tren Temporal

- Line chart jumlah berita berdasarkan waktu.
- Bar chart jumlah berita berdasarkan tahun atau bulan.
- Range slider untuk eksplorasi periode tertentu.
- Moving average untuk mengetahui kecenderungan tren pemberitaan.
- Perbandingan jumlah berita antarperiode.

#### Tab 2 — Analisis Distribusi & Anomali

- Histogram distribusi panjang judul berita.
- Histogram distribusi panjang isi artikel.
- Box plot panjang artikel untuk mengidentifikasi pencilan.
- Ringkasan statistik nilai minimum, maksimum, rata-rata, dan median.

#### Tab 3 — Analisis Kata Kunci

- Bar chart kata yang paling sering muncul.
- Analisis frekuensi kata berdasarkan judul berita.
- Analisis frekuensi kata berdasarkan isi artikel.
- Perbandingan frekuensi kata berdasarkan periode waktu.
- Eksplorasi kata kunci berdasarkan filter pengguna.

#### Tab 4 — Tabel Data Detail

- Tampilan tabel artikel berdasarkan hasil filter.
- Informasi tanggal, judul, dan tautan berita.
- Pencarian artikel berdasarkan kata kunci.
- Opsi membuka tautan berita asli.
- Opsi mengunduh ringkasan data terfilter dalam format CSV.

### 5.4 Wireframe Dashboard

```text
+----------------------------------------------------------+
|                    INDONEWS ANALYTICS                    |
|      Dashboard Analitik Pemberitaan Digital Indonesia    |
+----------------------------------------------------------+
| Sidebar Filter | Total     | URL    | Rata-rata | Periode |
|                | Artikel   | Unik   | Panjang   | Puncak  |
| - Tahun        +-----------------------------------------+
| - Rentang      | Tab 1: Tren Temporal                    |
|   Tanggal      | Tab 2: Distribusi & Anomali             |
| - Kata Kunci   | Tab 3: Analisis Kata Kunci              |
| - Kolom Teks   | Tab 4: Tabel Data Detail                |
| - Jumlah Data  +-----------------------------------------+
|                |                                         |
| [Reset Filter] |         Visualisasi Interaktif         |
|                |                Plotly                   |
|                |                                         |
|                +-----------------------------------------+
|                |          Tabel dan Download CSV         |
+----------------------------------------------------------+
```

Tampilan dashboard dirancang agar sederhana, informatif, responsif, dan mudah digunakan. Seluruh grafik utama akan menggunakan Plotly untuk mendukung interaksi seperti hover, zoom, dan eksplorasi data.

Visualisasi spasial tidak digunakan karena dataset tidak memiliki kolom wilayah atau koordinat geografis. Sebagai gantinya, dashboard menyediakan analisis kata kunci yang sesuai dengan karakteristik dataset berita.

---

## 6. Pembagian Tugas & Tanggung Jawab Anggota Tim

| Anggota Tim | Peran | Tanggung jawab yang terlacak |
|-------------|------------------------------|-------------------------------|
| Abdul Gofir Samjani | Aplikasi Frontend; merangkap Repo & Deploy Maintainer | Proposal dan arsitektur Phase 1, dashboard Phase 3, dokumentasi, infrastruktur CI/deploy |
| Fakhri Ziddan Akbar | Data Backend | Pipeline dan validasi Phase 2, kueri DuckDB/Polars, cache, dan test backend |

### Rencana Pembagian Tanggung Jawab Berdasarkan Fase

| Tahapan | Penanggung Jawab | Deliverable |
|---------|------------------|-------------|
| Phase 1: Pitch & Architecture | Abdul Gofir Samjani | Identitas kelompok, repository GitHub, validasi dataset, proposal topik, dan dokumen arsitektur |
| Phase 2: Data Pipeline & Query Engine | Fakhri Ziddan Akbar | Data pipeline, DuckDB, Polars, dan optimasi kueri |
| Phase 3: Streamlit UI & Deploy | Abdul Gofir Samjani | Dashboard Streamlit, visualisasi Plotly, Docker lokal, dan deployment Streamlit Community Cloud |
| Final Release & Video | Seluruh anggota | Dokumentasi akhir, video presentasi 3–4 menit, dan rilis setelah syarat terpenuhi |

Pembagian peran di atas dikonfirmasi oleh tim dan didukung oleh riwayat commit.

Setiap anggota bertanggung jawab terhadap pekerjaan yang dilakukan dan wajib mendokumentasikan kontribusinya melalui riwayat commit GitHub menggunakan akun masing-masing.

Seluruh anggota berkomitmen untuk memahami sistem yang dikembangkan serta bertanggung jawab terhadap integritas, fungsionalitas, dan hasil akhir produk data.

---

**Catatan:** Bagian awal dokumen berasal dari proposal Phase 1. Implementasi Phase 2 dan dashboard Phase 3 dijelaskan di bawah; dashboard publik menggunakan Streamlit Community Cloud.

### Status Realisasi Phase 2 (Data Pipeline & Query Engine)

- **Snapshot & Validasi (`src.pipeline`):** `data/processed/<revisi>/` menyimpan file Parquet hasil deduplikasi (`articles-00.parquet`–`articles-15.parquet` pada snapshot penuh, penomoran sesuai ID bucket `hash(link) % 16`, kompresi ZSTD, `ROW_GROUP_SIZE 8192`, `ORDER BY tanggal NULLS LAST`) beserta `validation.json` yang diterbitkan secara atomik. Pipeline memproses **1.149.789 baris mentah** dari 441 file menjadi **1.041.398 baris unik** (**1.029.485 URL unik**) tanpa Pandas.
- **Konfirmasi Rentang Temporal:** Tanggal valid berada pada rentang **10 Mei 2019** hingga **1 Oktober 2023** dengan rincian **4 artikel (2019)**, **133.808 artikel (2022)**, dan **806.183 artikel (2023)** (total **939.995**). Tidak ada artikel bertanggal valid pada **2020 dan 2021** (gap berasal dari data sumber). Sebanyak **101.403 baris unik** bertanggal tidak valid (`NaT`) tetap disimpan untuk analisis non-temporal dan dikecualikan otomatis saat `temporal=True`.
- **Query Engine, Transformasi & Cache (`src.queries`, `src.utils`, `src.cache`):** DuckDB menyediakan view `artikel` dengan SQL berparameter, Polars `LazyFrame` menangani fitur artikel/normalisasi/tokenisasi Unicode (negasi `tidak`, `bukan`, `belum`, `tanpa` dipertahankan), serta Streamlit `@st.cache_data(ttl=3600, max_entries=32)` menyimpan hasil agregasi kecil per revisi snapshot dan filter. Rincian lengkap metrik validasi tercatat di [`data/README.md`](../data/README.md).

---

## 7. Catatan Implementasi Phase 3

Bagian proposal Phase 1 di atas dipertahankan sebagai catatan rancangan. Implementasi dashboard memakai skema yang dapat diverifikasi dari dataset aktual: `date`, `link`, `title`, dan `text`. Dataset tidak memiliki kolom kategori atau wilayah, sehingga aplikasi tidak menampilkan distribusi kategori/wilayah buatan. Analisis sumber menggunakan domain yang diekstrak dari URL pada kolom `link`.

Tim menyatakan dosen telah mengizinkan penggunaan dataset IndoNews. Tanggal, media, dan bukti konfirmasi belum dicatat; izin ini tidak dianggap sebagai bukti bahwa sumber memiliki metadata kategori/wilayah atau tanggal valid pada setiap baris.

```mermaid
flowchart LR
    A[File Parquet di data/raw/] --> B[DuckDB: baca schema dan normalisasi tanggal]
    B --> C[DuckDB: filter, KPI dan agregasi]
    C --> D[Polars: frekuensi kata dari sampel terbatas]
    C --> E[Streamlit cache]
    D --> E
    E --> F[Streamlit: overview, tren, eksplorasi, kualitas]
    F --> G[Plotly interaktif dan tabel]
    F --> H[Streamlit Community Cloud; Docker untuk lokal]
```

### Perilaku implementasi

- `src/phase3_adapter.py` mengutamakan snapshot ringan lokal, lalu URL `hf://` yang dikonfigurasi, atau Parquet raw di `data/raw/`. Untuk sumber raw, adapter mencari part secara rekursif, memeriksa kolom `date`, `link`, `title`, `text`, dan membuka part dengan DuckDB `union_by_name`. Tanggal dinormalisasi memakai `TRY_CAST`; berkas sumber tidak ditulis ulang.
- Tren harian, bulanan, dan tahunan di `src/news_analytics.py` memakai `src/queries.py::query_agregasi_temporal` melalui view `artikel` yang disiapkan adapter. Filter judul/isi, rentang tanggal, dan status tanggal invalid diterjemahkan ke `FilterArtikel` sebelum kueri berparameter dijalankan. Tren mingguan tetap memakai kueri Phase 3 karena modul Phase 2 belum menyediakan interval minggu. Query `src/cache.py` tetap untuk `DatasetSnapshot` Phase 2; dashboard memakai cache yang cocok untuk sumber raw, processed, snapshot, dan `hf://`.
- DuckDB menghitung total, URL unik, kelengkapan, tren, histogram panjang teks, domain URL, dan tabel dengan filter terikat parameter. Pada raw/processed, Polars menghitung kata populer pada sampel deterministik maksimal 10.000 artikel terfilter; pada snapshot, daftar kata global berasal dari agregat offline dan tidak mengikuti filter.
- `st.cache_data` menyimpan ringkasan dataset selama 10 menit dan hasil analisis terfilter selama 5 menit. Kunci cache mencakup deskriptor sumber/revisi dan filter; hasil diberikan sebagai salinan antarpemanggilan. `st.cache_resource` tidak dipakai untuk koneksi DuckDB karena koneksi mutable bersama berisiko pada sesi dan kueri paralel. Adapter membuka koneksi per kueri dan menutupnya setelah hasil agregat kecil dibaca. Setiap kueri tetap membaca kolom yang dibutuhkan dari Parquet; aplikasi tidak menyalin seluruh dataset mentah ke session state.
- Tanggal invalid dipertahankan untuk analisis non-temporal; grafik waktu hanya memakai tanggal yang berhasil diparse. Tabel dan ekspor CSV dibatasi pada cuplikan yang diminta pengguna.
- Dashboard tidak menjalankan preprocessing Phase 2. Sumber lokal dapat berupa Parquet raw di `data/raw/` atau snapshot di `data/processed/`; sumber publik membaca Parquet snapshot dari Hugging Face Datasets. Jika sumber tidak tersedia, UI menampilkan pesan tanpa membuat statistik sintetis.

### Batas verifikasi Phase 3

Adapter menemukan 441 file Parquet sumber dengan skema `date`, `link`, `title`, dan `text`. Metadata snapshot lokal mencatat **1.041.398 baris**, **1.029.485 URL unik**, **101.403 tanggal tidak valid**, dan ukuran **69.476.947 byte**. Dataset lengkap hasil deduplikasi berukuran **839.249.174 byte**. Agregasi DuckDB pada snapshot mengonfirmasi puncak **Agustus 2023: 118.224 artikel**, domain `tribunnews.com`: **107.817 artikel**, dan rata-rata panjang isi **2.343,8 karakter**. Kueri baca saja melalui `hf://datasets/bigoooo/indonesian-news-processed/indonesian_news_dashboard.parquet` juga menghasilkan **118.224 artikel** untuk Agustus 2023.

Pada Python lokal 3.13.7 dan DuckDB 1.5.0, seluruh test menghasilkan **52 passed dan 8 subtests passed**. Menurut validasi Docker manual tim, image berbasis Python **3.12.16** berhasil dibangun dengan konteks **345,90 KB** dan penggunaan disk **1,98 GB**. Container `indonews-test-6e` healthy; dashboard `localhost:8502` membaca **1.041.398 artikel** dan menampilkan Forecasting sesuai artefak. Test container menghasilkan **51 passed, 1 skipped, 8 subtests passed**; test yang skipped khusus ACL Windows pada Linux. Ruff dan compileall lulus. Hasil ini membuktikan pengujian lokal, sedangkan GitHub Actions Python 3.12 dan deployment publik harus diverifikasi sendiri.

Dataset tidak memiliki kategori atau wilayah; domain URL hanya dipakai sebagai identitas sumber, bukan pengganti topik atau lokasi.
