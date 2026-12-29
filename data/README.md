# Dataset IndoNews Analytics

IndoNews Analytics menggunakan **Indonesian News AZ** oleh EstelerAI. Dataset ini berformat Parquet, berbahasa Indonesia, dan berlisensi **CC BY 4.0**. Gunakan atribusi kepada EstelerAI saat menampilkan atau membagikan hasil yang memakai dataset ini. [Dataset resmi di Hugging Face](https://huggingface.co/datasets/esteler-ai/idn-news-az) · [Lisensi CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Salinan lokal yang divalidasi berisi **441 file Parquet**, **1.149.789 baris**, dan **1.558.347.901 byte** (sekitar 1,56 GB).

| Kolom | Tipe sumber | Isi |
|---|---|---|
| `date` | `VARCHAR` | Tanggal publikasi dalam format `YYYY-MM-DD` atau nilai seperti `NaT` |
| `link` | `VARCHAR` | URL artikel |
| `title` | `VARCHAR` | Judul berita |
| `text` | `VARCHAR` | Isi lengkap berita |

## Penempatan data

Jika file belum tersedia, unduh Parquet dari tab **Files** pada repositori dataset, lalu letakkan di `data/raw/`. Pipeline mencari ekstensi `.parquet` secara rekursif, sehingga struktur seperti `data/raw/data_files/20190510.parquet` dapat langsung digunakan. Simpan file dataset dan hasil pipeline di folder lokal yang sudah tercakup dalam `.gitignore`. [File sumber](https://huggingface.co/datasets/esteler-ai/idn-news-az/tree/main/data_files)

## Preprocessing dan validasi

Jalankan dari folder utama repositori.

```powershell
python -m pip install -r requirements.txt
python -m src.pipeline
python -m src.pipeline --validate
```

Perintah pertama untuk pipeline membuat satu folder `data/processed/<revisi>/` berisi Parquet terdeduplikasi dan `validation.json`. Revisi dihitung dari nama relatif, ukuran, dan waktu modifikasi file sumber serta versi format pipeline. Pemrosesan ulang memakai hasil yang tersedia jika revisinya sama. Jika file mentah berubah, jalankan pipeline kembali untuk menerbitkan revisi baru. File lama tetap tersedia untuk proses yang masih membacanya.

Di `validation.json`, `file_count` menghitung 441 file sumber yang ditemukan secara rekursif. `parquet_files` mencantumkan seluruh file Parquet hasil deduplikasi (`articles-00.parquet`–`articles-15.parquet` pada snapshot penuh; penomoran mengikuti ID bucket hash `00`–`15`, sehingga bila ada bucket kosong pada dataset kecil, hanya bucket terisi yang ditulis dan tercatat). Pipeline menggabungkan baris dari file sumber ke partisi berdasarkan hash URL sebelum menulis hasilnya.

DuckDB memeriksa skema setiap file dan menggunakan `GROUP BY date, link, title, text` untuk menggabungkan baris identik. Parquet hasil preprocessing menyimpan empat kolom asli, `tanggal` bertipe `DATE`, `panjang_judul`, `panjang_isi`, dan `salinan` yang mencatat jumlah kemunculan baris asli. Tanggal sumber diparsing dengan `TRY_CAST` setelah pemeriksaan format ISO. Tanggal yang gagal diparsing menghasilkan `NULL` pada `tanggal`. Artikel tersebut tersedia untuk analisis non-temporal.

`--validate` menghitung ulang metrik hasil, memeriksa jumlah file dan jumlah baris dari metadata Parquet mentah, lalu mencocokkan hasil dengan `validation.json`. Pada laptop dengan batas sumber daya, gunakan opsi seperti `--memory-limit 768MB --threads 1`. Batas memori mengatur DuckDB. Pemrosesan memakai ruang disk sementara untuk partisi dan operasi DuckDB yang perlu melimpah ke disk.

### Izin folder di Windows

Jika `validation.json` pada revisi lama memunculkan `WinError 5`, bandingkan izin folder revisi dengan izin `data/processed` menggunakan `icacls`. Revisi yang dibuat oleh akun lain melalui direktori sementara Python dapat membawa ACL privat. Pemilik folder atau administrator yang berwenang dapat memulihkan pewarisan izin pada folder revisi tersebut dengan `icacls "<path-folder-revisi>" /reset`. Pipeline yang diperbarui memakai folder staging yang mewarisi izin `data/processed` sebelum snapshot diterbitkan. [Perilaku `mkdir` di Windows](https://docs.python.org/3.13/library/os.html#os.mkdir) · [Dokumentasi `icacls`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/icacls)

Jika folder lama tetap tidak dapat diakses, jalankan preprocessing dan validasi dengan opsi `--processed-dir` yang sama, mengarah ke folder baru yang dapat ditulis akun Anda.

## Hasil validasi Phase 2

| Ukuran | Mentah | Setelah deduplikasi |
|---|---:|---:|
| File Parquet | 441 | 16 |
| Baris | 1.149.789 | 1.041.398 |
| URL unik | 1.029.485 | 1.029.485 |
| Grup URL berulang | 9.017 | 239 |
| Tanggal valid | 1.048.368 | 939.995 |
| Tanggal tidak valid | 101.421 | 101.403 |
| Nilai kosong pada `date` | 0 | 0 |
| Nilai kosong pada `link` | 0 | 0 |
| Nilai kosong pada `title` | 0 | 0 |
| Nilai kosong pada `text` | 0 | 0 |

Deduplikasi menghapus **108.391 salinan identik**, termasuk 18 salinan dari baris bertanggal `NaT`. Nilai kosong berarti `NULL` atau string yang kosong setelah `trim`. Jumlah URL dihitung dari nilai `link` asli yang terisi. Grup URL berulang adalah satu URL yang muncul pada lebih dari satu baris di tahap bersangkutan. Setelah deduplikasi, 239 URL masih terkait dengan lebih dari satu baris yang berbeda pada setidaknya satu kolom.

Tanggal valid terawal adalah **10 Mei 2019** dan tanggal valid terakhir **1 Oktober 2023**. Agregasi tahunan setelah deduplikasi menemukan **4 artikel** pada 2019, **133.808 artikel** pada 2022, dan **806.183 artikel** pada 2023 (total **939.995**). Tidak terdapat artikel bertanggal valid pada **2020 dan 2021**—gap tahun tersebut berasal dari dataset sumber, bukan akibat penyaringan pipeline. Sisa **101.403** baris unik memiliki tanggal tidak valid (`NaT`) dan tetap disimpan di snapshot untuk analisis non-temporal.

## Aplikasi dashboard Phase 3

`app.py` memakai adapter yang mengutamakan snapshot ringan lokal jika tersedia, lalu URL `hf://` yang dikonfigurasi, atau Parquet raw di `data/raw/`. Untuk sumber raw, adapter mencari part secara rekursif dan memerlukan kolom `date`, `link`, `title`, dan `text`. Kolom `date` dikonversi dengan `TRY_CAST` ke `DATE`; nilai yang tidak valid tetap tersedia sebagai baris tanpa tanggal untuk analisis non-temporal.

DuckDB menghitung metrik dan agregasi dashboard. Pada sumber raw/processed, Polars menghitung frekuensi kata dari sampel deterministik maksimal 10.000 artikel terfilter; pada snapshot, daftar kata berasal dari agregat global offline dan tidak mengikuti filter. Streamlit menyimpan ringkasan dataset selama 10 menit dan hasil analisis terfilter selama 5 menit.

Pemrosesan Phase 2 memakai `data/raw/` sebagai sumber dan menerbitkan snapshot deduplikasi di `data/processed/<revisi>/`. Dashboard Phase 3 tidak menjalankan preprocessing. Saat membaca sumber raw, baris ditampilkan tanpa deduplikasi ulang; saat membaca snapshot olahan, dashboard memakai 1.041.398 baris hasil deduplikasi. Letakkan part raw yang hendak dianalisis di `data/raw/` beserta subfoldernya jika tidak memakai snapshot atau URL `hf://`.

Dataset besar tidak disimpan di Git. Hasil olahan tersedia di [Hugging Face Datasets](https://huggingface.co/datasets/abdulgofirsamjani/indonesian-news-processed); dashboard publik di [Streamlit Community Cloud](https://indonews-analytics.streamlit.app/) menggunakan `hf://datasets/abdulgofirsamjani/indonesian-news-processed/indonesian_news_dashboard.parquet`. Aplikasi membaca sumber Parquet tanpa mengubahnya.

## Berkas olahan dan snapshot publik

| Berkas | Ukuran lokal | Isi |
|---|---:|---|
| `indonesian_news_processed.parquet` | 839.249.174 byte (839,25 MB) | 1.041.398 baris hasil deduplikasi; empat kolom sumber dan `tanggal`, `panjang_judul`, `panjang_isi`, `salinan` |
| `indonesian_news_dashboard.parquet` | 69.476.947 byte (69,48 MB) | Jumlah baris sama; `text` tidak dimuat dan diganti ukuran teks serta `domain` untuk startup hemat memori |

`data/processed/validation_dashboard.json` tetap terlacak Git sebagai metadata snapshot, sedangkan Parquet besar tetap di luar Git. Metadata itu mencatat 1.029.485 URL unik, 101.403 tanggal tidak valid, dan rata-rata panjang isi 2.343,8 karakter. Agregasi DuckDB atas snapshot lokal mengonfirmasi puncak Agustus 2023 sebanyak 118.224 artikel dan `tribunnews.com` sebanyak 107.817 artikel.

Kolom sumber tidak mempunyai kategori atau wilayah. `domain` diturunkan dari URL untuk membandingkan sumber berita; domain tidak merepresentasikan topik ataupun lokasi liputan. Analisis kata pada teks penuh menggunakan sampel deterministik maksimal 10.000 artikel terfilter. Dashboard publik memakai snapshot ringan dan tidak memuat `text` saat startup; peringkat kata pada snapshot merupakan agregat global offline.

Tim menyatakan dosen telah mengizinkan penggunaan dataset IndoNews; tanggal, media, dan bukti konfirmasi belum dicatat. Ketiadaan metadata kategori/wilayah serta tanggal tidak valid tetap menjadi keterbatasan analisis dan tidak disembunyikan oleh persetujuan tersebut.

## Eksperimen forecasting offline

`python scripts/forecast_news_volume.py` membaca snapshot ringan dengan DuckDB dan menulis agregat harian, prediksi, metrik, serta metadata ke `data/forecasting/`. Berkas sumber tidak ditimpa. Tanggal yang tidak teramati dicatat sebagai celah, bukan volume nol. Hasil, split kronologis, dan keterbatasan prediksi satu hari ke depan dijelaskan di [`docs/forecasting.md`](../docs/forecasting.md). Segmen Forecasting di dashboard hanya membaca Parquet prediksi kecil serta JSON metrik/metadata; model tidak dilatih saat startup.
