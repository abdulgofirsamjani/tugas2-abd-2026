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

Sistem ini dirancang menggunakan DuckDB sebagai mesin kueri analitik, Polars untuk transformasi data, serta Streamlit dan Plotly sebagai antarmuka dan visualisasi interaktif. Dashboard akan dipublikasikan melalui HuggingFace Spaces sehingga dapat diakses secara online.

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
    B["DuckDB<br/>Pembacaan dan Deduplikasi Data"]
    C["DuckDB SQL Engine<br/>Filtering dan Agregasi"]
    D["Polars LazyFrame<br/>Transformasi dan Analisis Data"]
    E["Streamlit Caching Layer<br/>@st.cache_data"]
    F["Streamlit Interactive UI<br/>Sidebar, KPI dan Filter"]
    G["Plotly Visualizations<br/>Line Chart, Bar Chart dan Histogram"]
    H["HuggingFace Spaces<br/>Docker Deployment"]
    I["Pengguna Dashboard"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    F -->|Parameter Filter| C
```

### Penjelasan Aliran Data

1. Dataset Indonesian News AZ dalam format Parquet digunakan sebagai sumber data utama.
2. DuckDB membaca dataset secara langsung tanpa harus memuat seluruh data mentah ke dalam memori aplikasi.
3. DuckDB melakukan deduplikasi, filtering, serta agregasi sesuai kebutuhan analisis.
4. Polars melakukan transformasi lanjutan terhadap hasil kueri dan menghasilkan data terstruktur untuk visualisasi.
5. Hasil kueri dan transformasi disimpan sementara melalui mekanisme caching Streamlit.
6. Streamlit menyediakan antarmuka berupa filter interaktif, kartu KPI, dan tabel data.
7. Plotly digunakan untuk menampilkan hasil analisis dalam bentuk grafik interaktif.
8. Dashboard dikemas menggunakan Docker dan dipublikasikan melalui HuggingFace Spaces.
9. Pengguna dapat mengakses dan berinteraksi dengan dashboard melalui browser.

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

Strategi tersebut dirancang agar aplikasi dapat beroperasi secara efisien pada lingkungan HuggingFace Spaces dengan batas sumber daya yang tersedia.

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

| Anggota Tim | Tanggung Jawab Utama di Phase 1 - 4 |
|-------------|-------------------------------------|
| Abdul Gofir Samjani | Lead Architect, penanggung jawab seluruh Phase 1, pembentukan dan pengelolaan repository, validasi dataset, penyusunan proposal, perancangan arsitektur sistem, serta usulan tanggung jawab integrasi sistem dan deployment. |
| Fakhri Ziddan Akbar | Usulan penanggung jawab pengembangan data pipeline, penyusunan kueri analitik DuckDB, transformasi Polars, optimasi pemrosesan data, serta pengembangan dan pengujian dashboard. |

### Rencana Pembagian Tanggung Jawab Berdasarkan Fase

| Tahapan | Penanggung Jawab | Deliverable |
|---------|------------------|-------------|
| Phase 1: Pitch & Architecture | Abdul Gofir Samjani | Identitas kelompok, repository GitHub, validasi dataset, proposal topik, dan dokumen arsitektur |
| Phase 2: Data Pipeline & Query Engine | Fakhri Ziddan Akbar (Usulan) | Data pipeline, DuckDB, Polars, dan optimasi kueri |
| Phase 3: Streamlit UI & Staging Space | Seluruh anggota (Usulan) | Dashboard Streamlit, visualisasi Plotly, Docker, dan deployment HuggingFace Spaces |
| Final Release & Presentasi | Seluruh anggota (Usulan) | Final deployment, dokumentasi README.md, video demo, dan presentasi |

Berdasarkan kesepakatan kelompok, seluruh pengerjaan Phase 1 menjadi tanggung jawab Abdul Gofir Samjani. Pembagian tanggung jawab pada fase berikutnya akan difinalisasi berdasarkan kesepakatan seluruh anggota.

Setiap anggota bertanggung jawab terhadap pekerjaan yang dilakukan dan wajib mendokumentasikan kontribusinya melalui riwayat commit GitHub menggunakan akun masing-masing.

Seluruh anggota berkomitmen untuk memahami sistem yang dikembangkan serta bertanggung jawab terhadap integritas, fungsionalitas, dan hasil akhir produk data.

---

**Catatan:** Dokumen ini merupakan proposal rancangan produk data pada Phase 1. Implementasi data pipeline dan query engine telah diselesaikan pada Phase 2. Implementasi dashboard, visualisasi Plotly, Docker, dan deployment Hugging Face Spaces dirangkum pada catatan Phase 3 di bawah.

### Status Realisasi Phase 2 (Data Pipeline & Query Engine)

- **Snapshot & Validasi (`src.pipeline`):** `data/processed/<revisi>/` menyimpan file Parquet hasil deduplikasi (`articles-00.parquet`–`articles-15.parquet` pada snapshot penuh, penomoran sesuai ID bucket `hash(link) % 16`, kompresi ZSTD, `ROW_GROUP_SIZE 8192`, `ORDER BY tanggal NULLS LAST`) beserta `validation.json` yang diterbitkan secara atomik. Pipeline memproses **1.149.789 baris mentah** dari 441 file menjadi **1.041.398 baris unik** (**1.029.485 URL unik**) tanpa Pandas.
- **Konfirmasi Rentang Temporal:** Tanggal valid berada pada rentang **10 Mei 2019** hingga **1 Oktober 2023** dengan rincian **4 artikel (2019)**, **133.808 artikel (2022)**, dan **806.183 artikel (2023)** (total **939.995**). Tidak ada artikel bertanggal valid pada **2020 dan 2021** (gap berasal dari data sumber). Sebanyak **101.403 baris unik** bertanggal tidak valid (`NaT`) tetap disimpan untuk analisis non-temporal dan dikecualikan otomatis saat `temporal=True`.
- **Query Engine, Transformasi & Cache (`src.queries`, `src.utils`, `src.cache`):** DuckDB menyediakan view `artikel` dengan SQL berparameter, Polars `LazyFrame` menangani fitur artikel/normalisasi/tokenisasi Unicode (negasi `tidak`, `bukan`, `belum`, `tanpa` dipertahankan), serta Streamlit `@st.cache_data(ttl=3600, max_entries=32)` menyimpan hasil agregasi kecil per revisi snapshot dan filter. Rincian lengkap metrik validasi tercatat di [`data/README.md`](../data/README.md).

---

## 7. Catatan Implementasi Phase 3

Bagian proposal Phase 1 di atas dipertahankan sebagai catatan rancangan. Implementasi dashboard memakai skema yang dapat diverifikasi dari dataset aktual: `date`, `link`, `title`, dan `text`. Dataset tidak memiliki kolom kategori atau wilayah, sehingga aplikasi tidak menampilkan distribusi kategori/wilayah buatan. Analisis sumber menggunakan domain yang diekstrak dari URL pada kolom `link`.

```mermaid
flowchart LR
    A[File Parquet di data/raw/] --> B[DuckDB: baca schema dan normalisasi tanggal]
    B --> C[DuckDB: filter, KPI dan agregasi]
    C --> D[Polars: frekuensi kata dari sampel terbatas]
    C --> E[Streamlit cache]
    D --> E
    E --> F[Streamlit: overview, tren, eksplorasi, kualitas]
    F --> G[Plotly interaktif dan tabel]
    F --> H[Docker / Hugging Face Spaces, port 8501]
```

### Perilaku implementasi

- `src/phase3_adapter.py` menemukan file Parquet secara rekursif hanya di `data/raw/`, memeriksa kolom wajib `date`, `link`, `title`, dan `text`, lalu membuka part dengan DuckDB `union_by_name`. Kolom tanggal dinormalisasi menggunakan `TRY_CAST`; sumber Parquet tidak ditulis atau dimodifikasi.
- DuckDB menghitung total, URL unik, kelengkapan, tren, histogram panjang teks, domain URL, dan tabel dengan filter terikat parameter. Polars menghitung kata populer pada sampel deterministik maksimal 10.000 artikel terfilter.
- Streamlit menyimpan ringkasan dataset selama 10 menit dan hasil analisis terfilter selama 5 menit. Setiap kueri tetap membaca kolom yang dibutuhkan dari Parquet; aplikasi tidak menyalin seluruh dataset mentah ke session state.
- Tanggal invalid dipertahankan untuk analisis non-temporal; grafik waktu hanya memakai tanggal yang berhasil diparse. Tabel dan ekspor CSV dibatasi pada cuplikan yang diminta pengguna.
- Dashboard tidak menjalankan preprocessing Phase 2 dan tidak membutuhkan `data/processed/`. Jika file tidak tersedia, UI menampilkan petunjuk penempatan data tanpa membuat statistik sintetis. Skema yang tidak cocok menghasilkan pesan error yang menyebut kolom wajib yang kurang.

### Batas verifikasi Phase 3

Adapter berhasil menemukan 441 file Parquet di `data/raw/` dan memeriksa skema `date`, `link`, `title`, dan `text`. Tes integrasi Phase 3 memakai fixture Parquet kecil untuk memverifikasi discovery rekursif, analitik DuckDB/Polars, dan empat halaman Streamlit. Statistik penuh pada dataset dan deployment Hugging Face Space belum diverifikasi.
