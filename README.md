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

## Perubahan yang Diperlukan pada `measure.py`

Perubahan berikut belum diterapkan di repositori.

| Masalah | Perubahan |
|---------|-----------|
| Panjang dan lebar hanya dihitung pada satu sumbu, sehingga mengecil saat objek miring | Gunakan jarak 3D penuh `dist()` |
| Urutan klik mudah tertukar dengan diagonal | Perjelas nama titik: 3 kiri bawah, 4 kanan bawah, 5 kiri atas |
| Diagonal dan jarak mahasiswa ke objek belum dihitung | Tambahkan kedua besaran |
| Titik yang jatuh ke latar menghasilkan tinggi di atas 200 cm | Tolak frame jika kedalaman antartitik berbeda jauh |

### 1. Daftar besaran dan nama titik

Ganti `ASLI_KEYS`, `LABELS`, dan `MEAS`.

```python
ASLI_KEYS = ("tinggi_orang", "panjang_objek", "lebar_objek", "diagonal_objek", "jarak_orang_objek")
LABELS = ("Kepala", "Kaki", "Pojok kiri bawah objek", "Pojok kanan bawah", "Pojok kiri atas")
# (kunci, nama tampil, indeks titik A, indeks titik B, warna BGR); None = tidak digambar sebagai garis
MEAS = (
    ("tinggi_orang", "tinggi orang", 0, 1, (0, 255, 0)),
    ("panjang_objek", "panjang objek", 2, 3, (255, 150, 0)),
    ("lebar_objek", "lebar objek", 2, 4, (0, 165, 255)),
    ("diagonal_objek", "diagonal objek", 3, 4, (255, 0, 255)),
    ("jarak_orang_objek", "jarak orang-objek", None, None, (255, 255, 0)),
)
```

### 2. Gambar garis

Ganti fungsi `draw_results` agar garis ditarik langsung antartitik.

```python
def draw_results(img, pts, vals):
    for i, p in enumerate(pts):
        if p is not None:
            c = (int(round(p[0])), int(round(p[1])))
            cv2.circle(img, c, 5, (0, 0, 255), -1)
            text_box(img, str(i + 1), (c[0] + 8, c[1] - 8), GREEN, 0.5, 1)
    for key, name, a, b, color in MEAS:
        if a is None or pts[a] is None or pts[b] is None:
            continue
        pa = (int(round(pts[a][0])), int(round(pts[a][1])))
        pb = (int(round(pts[b][0])), int(round(pts[b][1])))
        cv2.line(img, pa, pb, color, 2, cv2.LINE_AA)
        v = vals[key]
        txt = f"{name}: {v:.1f} cm" if v is not None else f"{name}: N/A"
        text_box(img, txt, ((pa[0] + pb[0]) // 2 + 8, (pa[1] + pb[1]) // 2 + 18), color, 0.55, 1)
```

### 3. Perhitungan

Di dalam loop `main()`, ganti baris `P = [...]` beserta blok `vals = {...}`.

```python
P = [m.xyz(*p) if p is not None else None for p in pts]

# buang titik yang jatuh ke latar: kedalaman antar titik satu benda tidak boleh beda jauh
orang_ok = P[0] is not None and P[1] is not None and abs(P[0][2] - P[1][2]) < 50
objek = P[2:5]
objek_ok = all(p is not None for p in objek) and np.ptp([p[2] for p in objek]) < 30

jarak = None
if orang_ok and objek_ok:
    pusat_orang = (P[0] + P[1]) / 2
    pusat_objek = (P[3] + P[4]) / 2  # tengah diagonal
    jarak = dist(pusat_orang, pusat_objek)

vals = {
    "tinggi_orang": dist(P[0], P[1]) if orang_ok else None,
    "panjang_objek": dist(P[2], P[3]) if objek_ok else None,
    "lebar_objek": dist(P[2], P[4]) if objek_ok else None,
    "diagonal_objek": dist(P[3], P[4]) if objek_ok else None,
    "jarak_orang_objek": jarak,
}
```

Batas 50 cm dan 30 cm adalah nilai awal dan perlu disesuaikan saat pengujian.

### 4. Kolom CSV

Ganti baris header:

```python
wcsv.writerow(["frame"] + [k + "_cm" for k, *_ in MEAS] + ["Z_orang_cm", "Z_objek_cm"])
```

Ganti penulisan per frame (di dalam blok `if new_frame ...`):

```python
zs = [p[2] for p in P[:2] if p is not None]
wcsv.writerow([idx] + [rnd(vals[k]) for k, *_ in MEAS]
              + [rnd(float(np.median(zs)) if zs else None, 1),
                 rnd(P[2][2] if P[2] is not None else None, 1)])
```

Jarak mahasiswa ke objek dihitung dari titik tengah kepala-kaki ke titik tengah objek. Tebal objek masih memerlukan titik keenam pada sisi samping objek.

## Keterbatasan

- Tebal objek tidak diukur.
- Jarak antara mahasiswa dan objek belum dihitung. Selisih Z keduanya hanya menunjukkan beda kedalaman, bukan jarak 3D.
- Pada 33 dari 408 frame (8%), tinggi mahasiswa terbaca di atas 200 cm, kemungkinan karena titik jatuh ke latar belakang. Tanpa frame tersebut mediannya 153,5 cm.
- Perbandingan dengan kamera tunggal belum dilakukan.