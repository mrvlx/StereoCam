# StereoCam

Proyek 2 Pengolahan Citra dan Video. Dua kamera USB dipakai untuk mengukur tinggi orang, ukuran objek yang dipegang, dan jaraknya dari kamera. Dibuat dengan Python, OpenCV, dan NumPy.

[![Google Drive](https://img.shields.io/badge/Video%20Demo-Google%20Drive-4285F4?logo=googledrive&logoColor=white)](https://drive.google.com/drive/folders/12h2WSB654UHAqUXi137RQAoF5-IDxmK8)

## Isi repo

- `common.py` : pengaturan kamera dan fungsi yang dipakai bersama
- `capture.py` : ambil foto papan catur dari dua kamera
- `calibrate.py` : kalibrasi dan rektifikasi, hasilnya `stereo.npz`
- `measure.py` : pengukuran langsung, sekaligus merekam video dan menyimpan CSV
- `calib/` : 25 pasang foto kalibrasi
- `hasil akhir/` : video, CSV, dan screenshot

## Cara menjalankan

```bash
pip install "opencv-python<5" numpy
python capture.py --left 1 --right 2
python calibrate.py --sq 2.5
python measure.py --left 1 --right 2
```

Nomor kamera bisa berbeda di tiap laptop. Pakai OpenCV 4, karena `calibrate.py` error di OpenCV 5.0.

## Cara kerja

Kalibrasi memakai papan catur 9×6 sudut dalam dengan kotak 2,5 cm. Tiap kamera dikalibrasi sendiri dulu, baru keduanya sebagai pasangan. Setelah itu gambar direktifikasi supaya titik yang sama ada di baris yang sama pada kamera kiri dan kanan.

Disparitas dihitung dengan StereoSGBM, lalu diubah menjadi jarak:

```
Z = f × B / d
X = (u − cx) × Z / f
Y = (v − cy) × Z / f
```

`f` adalah panjang fokus (piksel), `B` jarak antar kamera, dan `d` disparitas. Titik yang diklik di video diikuti dengan optical flow, jadi tetap menempel saat orangnya bergerak.

## Hasil kalibrasi

| Parameter | Nilai |
|-----------|-------|
| Pasangan foto | 25 |
| Resolusi | 1280 × 720 |
| RMS kamera 1 / kamera 2 | 0,295 px / 0,350 px |
| RMS stereo | 0,452 px |
| Baseline | 10,60 cm |
| Selisih baris setelah rektifikasi | rata-rata 0,368 px (maks. 6,548 px) |

![Sebelum dan sesudah rektifikasi](calib/bukti_gabungan.png)

## Hasil pengukuran

Angka program diambil dari median semua frame yang terbaca, kecuali panjang objek.

| Besaran | Meteran | Program | Galat |
|---------|---------|---------|-------|
| Tinggi orang | 170 cm | 153,8 cm | 9,5% |
| Jarak orang ke kamera | ±325 cm | 297,2 cm | 8,6% |
| Panjang objek | 20 cm | ±19,5 cm | 2,5% |
| Lebar objek | 18 cm | 15,8 cm | 12,2% |
| Diagonal objek | 30 cm | 24,7 cm | 17,7% |

Jarak objek ke kamera terbaca 281,3 cm. Program berjalan di sekitar 9,3 FPS.

Hampir semua hasil lebih kecil dari ukuran asli. Untuk tinggi orang, penyebab utamanya kelihatannya dari jarak: kalau hasilnya dikalikan 325/297,2, tingginya jadi sekitar 168 cm. Ukuran kotak papan catur dan jarak antar kamera perlu dicek lagi.

Diagonal 30 cm dari meteran juga perlu diukur ulang. Dengan sisi 20 cm dan 18 cm, diagonalnya seharusnya sekitar 26,9 cm.

![Screenshot akhir pengukuran](hasil%20akhir/shot_akhir.png)

### Video

Cuplikan di bawah dipercepat 4 kali. Klik untuk membuka video penuhnya.

[![Cuplikan video pengukuran](hasil%20akhir/preview_ukur.gif)](hasil%20akhir/hasil_ukur_h264.mp4)

## Perbandingan dengan satu kamera

Satu kamera tidak bisa menghitung jarak sendiri, jadi jaraknya dimasukkan dari hasil meteran (±325 cm):

```
ukuran (cm) = panjang di piksel × jarak / f
```

Contohnya tinggi orang: 577 px × 325 / 1115 ≈ 168 cm. Hitungan ini memakai gambar utama di `hasil_ukur.mp4` (tampilan dari salah satu kamera), bukan video terpisah.

| Besaran | Meteran | Dua kamera | Satu kamera |
|---------|---------|------------|-------------|
| Tinggi orang | 170 cm | 153,8 cm (9,5%) | ±168 cm (1,1%) |
| Panjang objek | 20 cm | ±19,5 cm (2,5%) | ±22,5 cm (12,5%) |
| Lebar objek | 18 cm | 15,8 cm (12,2%) | ±18,3 cm (1,4%) |
| Diagonal objek | 30 cm | 24,7 cm (17,7%) | ±28,5 cm (4,9%) |

Angka satu kamera terlihat lebih dekat di beberapa ukuran, tapi itu karena jaraknya sudah diberi tahu dari meteran. Dua kamera harus memperkirakan jaraknya sendiri. Objek juga dianggap berjarak 325 cm, sama dengan orangnya, padahal bisa saja lebih dekat.

## Masalah pada ukuran objek

Waktu merekam, titik 3 diklik di pojok kanan atas, titik 4 di kanan bawah, dan titik 5 di kiri bawah. Akibatnya:

- garis 3-4 (tertulis "lebar") memang lebar objek, 15,8 cm
- garis 3-5 (tertulis "tinggi") ternyata diagonal, 24,7 cm
- garis 4-5, yaitu panjang objek, tidak ikut diukur

![Titik yang diklik](hasil%20akhir/koreksi_titik.png)

Panjangnya dihitung belakangan. Dengan Pythagoras, √(24,7² − 15,8²) ≈ 19,0 cm. Dari posisi titik di 14 frame video hasilnya sekitar 19,5 cm, dengan anggapan ketiga titik sama jauh dari kamera.

Selain itu, `measure.py` yang ada di repo menghitung ukuran objek hanya pada sumbu X atau Y, sedangkan angka di video sesuai dengan jarak 3D. Jadi kalau kode sekarang dijalankan pada objek yang miring, hasilnya akan lebih kecil.

## Percobaan deteksi otomatis

Sebelumnya sudah dicoba deteksi otomatis dengan HOG dan HSV dari OpenCV, tapi objeknya tidak terdeteksi. Kemungkinan penyebabnya:

- Detektor bawaan HOG hanya untuk mengenali orang, bukan benda yang dipegang.
- HSV mencari benda berdasarkan warna, sedangkan warna kotak pensil yang dipakai tidak terlalu mencolok.
- Sinar matahari di tempat pengambilan terlalu terang, sehingga warna benda tampak pudar dan sulit dibedakan dari latar.

Karena itu pengukuran memakai titik yang diklik manual. Titiknya cukup diklik sekali, lalu diikuti dengan optical flow. Jarak dan ukurannya tetap dihitung dari disparitas dua kamera.

## Yang perlu diubah di `measure.py`

Bagian ini belum diterapkan ke kode di repo dan belum dicoba dengan kamera langsung. Alasannya keterbatasan alat: hanya ada 1 kamera untuk satu kelas berisi kurang lebih 50 orang, sehingga pemakaiannya bergantian.

Urutan klik objek yang baru: 3 pojok kiri bawah, 4 pojok kanan bawah, 5 pojok kiri atas.

### 1. Daftar ukuran dan nama titik

Ganti `ASLI_KEYS`, `LABELS`, dan `MEAS`. Di sini ditambah diagonal dan jarak orang ke objek.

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

Ganti fungsi `draw_results` supaya garisnya ditarik langsung dari titik ke titik.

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

Ganti baris `P = [...]` dan blok `vals = {...}` di dalam `main()`. Ukuran objek sekarang memakai `dist()`. Frame yang titiknya nyasar ke latar belakang juga dibuang.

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

Angka 50 cm dan 30 cm masih perkiraan awal, sesuaikan saat dicoba.

### 4. CSV

Header:

```python
wcsv.writerow(["frame"] + [k + "_cm" for k, *_ in MEAS] + ["Z_orang_cm", "Z_objek_cm"])
```

Isi per frame:

```python
zs = [p[2] for p in P[:2] if p is not None]
wcsv.writerow([idx] + [rnd(vals[k]) for k, *_ in MEAS]
              + [rnd(float(np.median(zs)) if zs else None, 1),
                 rnd(P[2][2] if P[2] is not None else None, 1)])
```

## Yang belum selesai

- Tinggi/tebal objek belum diukur (butuh titik keenam di sisi samping).
- Jarak orang ke objek belum ada di hasil rekaman.
- Ada 33 dari 408 frame yang membaca tinggi orang di atas 200 cm. Tanpa frame itu mediannya 153,5 cm.
- Video khusus untuk satu kamera belum ada, karena hanya ada 1 kamera yang dipakai bergantian oleh sekitar 50 orang. Perbandingan di atas dihitung dari rekaman stereo.
