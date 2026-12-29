# Studi forecasting volume artikel harian

## Tujuan dan sumber

Target adalah **jumlah artikel per hari dalam arsip IndoNews**, bukan seluruh pemberitaan Indonesia. Eksperimen offline membaca `data/processed/indonesian_news_dashboard.parquet` dengan DuckDB dan mengirim hanya agregat harian ke Python. Sumber Parquet tidak diubah. Jalankan ulang dari akar repo:

```bash
python scripts/forecast_news_volume.py
```

Output berada di `data/forecasting/`. Script memerlukan dependensi pada `requirements.txt`; DuckDB dipin ke 1.5.0. Hasil di bawah diperoleh dengan Python 3.13.7, DuckDB 1.5.0, dan scikit-learn 1.10.0.

## Cakupan data dan kebijakan tanggal

Snapshot berisi 1.041.398 artikel, dengan 939.995 tanggal valid dan 101.403 tanggal tidak valid. Agregasi menghasilkan **440 hari teramati** pada 2019-05-10 sampai 2023-10-01. Dari 1.606 hari kalender, **1.166 hari tidak tercatat** dalam 12 celah; celah terpanjang adalah 879 hari. Hari yang tidak tercatat tidak diasumsikan memiliki nol artikel.

Eksperimen memilih rentang kontinu terpanjang, **2022-08-01–2023-10-01 (427 hari)**. Setelah 28 hari awal dipakai untuk lag, tersedia **399 sampel**. Hari teramati di luar rentang ini tetap ada di `daily_article_volume.parquet`, tetapi tidak dipakai untuk melatih atau mengevaluasi model.

| Bagian | Sampel | Periode |
|---|---:|---|
| Train | 239 | 2022-08-29–2023-04-24 |
| Validation | 79 | 2023-04-25–2023-07-12 |
| Test | 81 | 2023-07-13–2023-10-01 |

Pembagian 60%/20%/sisa dilakukan menurut waktu tanpa pengacakan. Random Forest dilatih hanya pada train; validation dipakai memilih metode berdasarkan MAE, sedangkan test dipakai menilai hasil akhir. Tidak ada tuning dengan data test.

## Fitur dan metode

Untuk tanggal target `t`, fitur adalah volume aktual `t-1`, `t-7`, `t-14`, `t-28`; rata-rata 7 dan 28 hari **sebelum** `t`; serta sinus/kosinus hari dalam pekan dan bulan target. Rolling mean tidak mencakup nilai pada `t`. Persistence memprediksi volume `t-1`, seasonal naive memprediksi `t-7`, dan Random Forest Regressor memakai 300 pohon, `max_depth=8`, `min_samples_leaf=3`, `random_state=42`, `n_jobs=1`.

Evaluasi bersifat **satu hari ke depan**: pada setiap hari validation/test, volume aktual hari-hari sebelumnya diasumsikan sudah tersedia. Ini bukan prediksi banyak hari sekaligus dari satu tanggal awal.

## Evaluasi aktual

| Metode | Validation MAE | RMSE | R² | Test MAE | RMSE | R² |
|---|---:|---:|---:|---:|---:|---:|
| Persistence | 538,59 | 785,74 | 0,0695 | 687,52 | 988,29 | −0,1107 |
| Seasonal naive 7 hari | **392,78** | **593,06** | **0,4699** | **306,21** | **553,16** | **0,6521** |
| Random Forest | 704,43 | 887,82 | −0,1880 | 1.054,06 | 1.245,01 | −0,7626 |

**Seasonal naive 7 hari dipilih** karena MAE validation paling rendah; hasil test juga lebih baik daripada kedua pembanding. Random Forest tidak menjadi metode utama. Volume train paling tinggi 3.427 artikel per hari, sedangkan test mencapai 4.676; pergeseran tingkat volume ini menyulitkan model pohon yang diuji untuk mengikuti nilai baru. Hasil ini tidak membuktikan bahwa metode seasonal naive akan selalu unggul pada data lain.

## Artefak dan batas penggunaan

| Berkas | Isi |
|---|---|
| `daily_article_volume.parquet` | 440 tanggal teramati dan volume aktual; tanggal yang tidak teramati tidak dibuat sebagai baris nol |
| `forecast_predictions.parquet` | 160 baris validation/test, aktual dan prediksi ketiga metode |
| `forecast_metrics.json` | MAE, RMSE, R² pada validation dan test |
| `forecast_metadata.json` | Sumber, cakupan kalender, daftar tanggal hilang, rentang kontinu, fitur, split, parameter, metode terbaik, metrik, dan keterbatasan |

Arsip berhenti pada 2023-10-01, mengandung celah besar sebelum Agustus 2022, dan dapat mencerminkan pola pengumpulan data selain pola publikasi berita. Karena lag pada test memakai volume aktual sebelumnya, hasil ini tidak boleh dipakai sebagai klaim akurasi forecast banyak hari setelah akhir arsip. Segmen Forecasting pada halaman Analisis **membaca artefak prediksi offline** dan menampilkan periode, metrik, serta batasan ini; training tidak dijalankan saat startup. Filter artikel umum tidak mengubah eksperimen yang sudah dihitung tersebut.
