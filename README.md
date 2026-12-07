# StereoCam: Pengukuran Dimensi dan Jarak dengan Kamera Stereo

Program Python dan OpenCV untuk mengukur tinggi mahasiswa, dimensi objek, dan jarak terhadap kamera menggunakan dua kamera USB.

Proyek 2 mata kuliah Pengolahan Citra dan Video.

## Daftar Tugas

| No | Tugas | Status |
|----|-------|--------|
| 0 | Kalibrasi stereo kamera dengan papan catur | Selesai |
| 1 | Menghitung jarak, tinggi, panjang, dan lebar objek serta mahasiswa dalam video | Sebagian (lihat Keterbatasan) |
| 2 | Menampilkan FPS | Selesai |
| 3 | Membandingkan dengan kamera tunggal | Belum dilakukan |

## Struktur

| Berkas | Fungsi |
|--------|--------|
| `common.py` | Konfigurasi dan pembacaan dua kamera |
| `capture.py` | Pengambilan pasangan foto papan catur |
| `calibrate.py` | Kalibrasi stereo dan rektifikasi, menghasilkan `stereo.npz` |
| `measure.py` | Pengukuran langsung, perekaman video, dan pencatatan CSV |
| `calib/` | 25 pasang foto kalibrasi |
| `hasil akhir/` | Video, CSV, dan tangkapan layar hasil pengukuran |

## Cara Menjalankan

```bash
pip install "opencv-python<5" numpy
python capture.py --left 1 --right 2
python calibrate.py --sq 2.5
python measure.py --left 1 --right 2
```

Indeks kamera disesuaikan dengan perangkat. `calibrate.py` gagal dijalankan pada OpenCV 5.0.

## Metode

1. **Kalibrasi.** Papan catur 9×6 sudut dalam dengan sisi kotak 2,5 cm. Setiap kamera dikalibrasi terpisah, lalu dikalibrasi sebagai pasangan stereo.
2. **Rektifikasi.** Citra kiri dan kanan disejajarkan sehingga titik yang sama berada pada baris yang sama.
3. **Disparitas.** Dihitung dengan StereoSGBM.
4. **Kedalaman.** `Z = f × B / d`, dengan `f` panjang fokus (piksel), `B` jarak antarkamera, dan `d` disparitas.
5. **Koordinat 3D.** `X = (u − cx) × Z / f` dan `Y = (v − cy) × Z / f`.
6. **Pelacakan.** Titik yang diklik diikuti dengan optical flow Lucas-Kanade.

## Hasil Kalibrasi

| Parameter | Nilai |
|-----------|-------|
| Pasangan foto valid | 25 |
| Resolusi | 1280 × 720 |
| RMS kamera pertama | 0,295 px |
| RMS kamera kedua | 0,350 px |
| RMS stereo | 0,452 px |
| Baseline | 10,60 cm |
| Selisih baris setelah rektifikasi | rata-rata 0,368 px, maksimum 6,548 px |

![Sebelum dan sesudah rektifikasi](calib/bukti_gabungan.png)

## Hasil Pengukuran

Nilai berupa median seluruh frame yang terukur.

| Besaran | Hasil | Jumlah frame |
|---------|-------|--------------|
| Tinggi mahasiswa | 153,8 cm | 408 |
| Panjang objek (sisi mendatar) | ±19–20 cm (hitung ulang) | - |
| Lebar objek (sisi tegak) | 15,8 cm | 232 |
| Jarak mahasiswa ke kamera (Z) | 297,2 cm | 408 |
| Jarak objek ke kamera (Z, titik 3) | 281,3 cm | 263 |
| Kecepatan pemrosesan | 9,3 FPS | 972 |

### Evaluasi terhadap Ukuran Manual

Galat = |hasil program − ukuran manual| / ukuran manual × 100%.

| Besaran | Manual | Program | Galat |
|---------|--------|---------|-------|
| Tinggi mahasiswa | 170 cm | 153,8 cm | 9,5% |
| Jarak mahasiswa ke kamera (Z) | ±325 cm | 297,2 cm | 8,6% |
| Panjang objek | 20 cm | ±19,5 cm (hitung ulang) | 2,5% |
| Lebar objek | 18 cm | 15,8 cm | 12,2% |
| Diagonal objek | 30 cm | 24,7 cm | 17,7% |

Program cenderung membaca lebih kecil. Galat tinggi mahasiswa sebanding dengan galat Z: jika tinggi diskalakan dengan 325/297,2, hasilnya sekitar 168 cm. Hal ini menunjukkan sumber galat utama ada pada estimasi kedalaman. Kemungkinan penyebabnya adalah ukuran kotak papan catur atau baseline yang berbeda dari nilai pada kalibrasi, tetapi keduanya belum diperiksa.

Ukuran manual diagonal (30 cm) tidak konsisten dengan panjang 20 cm dan lebar 18 cm, yang secara geometri menghasilkan diagonal sekitar 26,9 cm.

![Tampilan akhir pengukuran](hasil%20akhir/shot_akhir.png)

### Video Hasil Pengukuran

Cuplikan dipercepat 4 kali. Klik gambar untuk membuka video lengkap (104 detik).

[![Cuplikan video pengukuran](hasil%20akhir/preview_ukur.gif)](hasil%20akhir/hasil_ukur_h264.mp4)

## Masalah: Label Dimensi Objek Keliru

Pada rekaman, titik diklik di pojok kanan atas (3), kanan bawah (4), dan kiri bawah (5). Program menganggap garis 3–4 sebagai lebar dan garis 3–5 sebagai tinggi.

| Garis | Label pada video dan CSV | Arti sebenarnya | Nilai |
|-------|--------------------------|-----------------|-------|
| 3–4 | lebar objek | **lebar** objek (sisi tegak) | 15,8 cm |
| 3–5 | tinggi objek | **diagonal** objek | 24,7 cm |
| 4–5 | tidak diukur | **panjang** objek (sisi mendatar) | ±19–20 cm |

![Koreksi arti garis](hasil%20akhir/koreksi_titik.png)

Panjang tidak dihitung oleh program saat perekaman. Nilainya diperoleh kembali dengan dua cara:

- Teorema Pythagoras: √(24,7² − 15,8²) ≈ 19,0 cm.
- Posisi titik pada 14 frame video dengan Z titik 3: median 19,5 cm. Sudut di titik 4 sekitar 88°, sesuai dengan bentuk persegi panjang.

Cara kedua menganggap titik 4 dan 5 sama jauhnya dengan titik 3. Kedua nilai adalah perkiraan.

**Catatan versi kode.** `measure.py` di repositori menghitung lebar hanya dari selisih sumbu X dan tinggi hanya dari sumbu Y. Angka pada rekaman sesuai dengan jarak 3D penuh, sehingga rekaman dibuat dengan perhitungan yang berbeda. Menjalankan kode saat ini pada objek yang miring akan menghasilkan nilai yang lebih kecil.

## Keterbatasan

- Tebal objek tidak diukur.
- Jarak antara mahasiswa dan objek belum dihitung. Selisih Z keduanya hanya menunjukkan beda kedalaman, bukan jarak 3D.
- Pada 33 dari 408 frame (8%), tinggi mahasiswa terbaca di atas 200 cm, kemungkinan karena titik jatuh ke latar belakang. Tanpa frame tersebut mediannya 153,5 cm.
- Perbandingan dengan kamera tunggal belum dilakukan.