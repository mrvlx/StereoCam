"""Tahap 4 - ukur tinggi orang + objek (cm) LIVE dari dua kamera stereo, sambil MEREKAM hasilnya.

    python measure.py --asli tinggi_orang=170 lebar_objek=18 tinggi_objek=24
    python measure.py --scale 1 --zmin 40      # lebih detail / benda lebih dekat

Cara kerja (semua live, tidak ada gambar beku):
  1. Video live langsung tampil dan LANGSUNG direkam (hasil_ukur.mp4, titik REC berkedip).
  2. Klik titik langsung di video live, urut:
        1 Kepala | 2 Kaki | 3 Sudut kiri bawah objek | 4 Ujung kanan | 5 Ujung atas
     Tiap titik yang sudah diklik langsung dilacak (optical flow), jadi aman kalau orangnya bergerak.
     Mau klik lebih presisi: tekan spasi (pause), klik, tekan spasi lagi.
  3. Titik yang hilang dari pelacakan dilepas, tinggal diklik lagi (otomatis titik yang kosong).
  4. Tiap titik diubah ke 3D (X, Y, Z cm) dari peta disparity, jarak = norma selisih.
     Hasil: tinggi orang, lebar objek, tinggi objek (tebal objek tidak diukur).
     Arahkan mouse ke mana saja untuk melihat Z (cm) di titik itu.

--asli : ukuran asli hasil meteran -> error % tampil di panel (opsional)
Tombol : spasi pause | u hapus titik terakhir | r ulang semua titik | ESC selesai & simpan
Output : hasil_ukur.mp4 (rekaman tampilan live), hasil_manual.csv (per frame), shot_akhir.png
"""
import argparse
import csv
import os
import time

import cv2
import numpy as np

from common import CALIB_FILE, FPS, GREEN, RED, WHITE, YELLOW, StereoPair, banner

FONT = cv2.FONT_HERSHEY_SIMPLEX
ASLI_KEYS = ("tinggi_orang", "lebar_objek", "tinggi_objek")
LABELS = ("Kepala", "Kaki", "Asal objek (pojok)", "Ujung lebar", "Ujung tinggi")
# (kunci, nama tampil, indeks titik A, indeks titik B, warna BGR)
MEAS = (
    ("tinggi_orang", "tinggi orang", 0, 1, (0, 255, 0)),
    ("lebar_objek", "lebar objek", 2, 3, (255, 150, 0)),
    ("tinggi_objek", "tinggi objek", 2, 4, (0, 165, 255)),
)


class StereoMeasurer:
    def __init__(self, calib_file, scale, z_min=80, z_max=500):
        if not os.path.exists(calib_file):
            raise FileNotFoundError(f"{calib_file} belum ada, jalankan calibrate.py dulu")
        d = np.load(calib_file)
        # map fixed-point -> remap jauh lebih cepat
        mL = cv2.convertMaps(d["mLx"], d["mLy"], cv2.CV_16SC2)
        mR = cv2.convertMaps(d["mRx"], d["mRy"], cv2.CV_16SC2)
        self.maps = (*mL, *mR)
        P1, P2 = d["P1"], d["P2"]
        baseline = float(-P2[0, 3] / P2[0, 0])
        self.reverse_maps = baseline < 0
        left_projection = P2 if self.reverse_maps else P1
        self.f, self.cx, self.cy = left_projection[0, 0], left_projection[0, 2], left_projection[1, 2]
        self.B = abs(baseline)  # baseline (cm)
        stored_swap = bool(d["camera_swapped"]) if "camera_swapped" in d else False
        self.camera_swapped = stored_swap or self.reverse_maps
        self.size = tuple(int(x) for x in d["size"])
        self.s = scale
        self.z_max = z_max  # Z di atas ini dianggap sampah (disparity terlalu kecil)
        # rentang disparity secukupnya: cuma sampai benda sedekat z_min (cm). Makin kecil = makin cepat
        need = self.f * self.B / z_min * scale
        num_disp = int(min(256, max(16, np.ceil(need / 16) * 16)))
        self.num_disp = num_disp
        self.disp = None
        self.sgbm = cv2.StereoSGBM_create(
            minDisparity=0, numDisparities=num_disp, blockSize=5, P1=8 * 25, P2=32 * 25,
            disp12MaxDiff=1, uniquenessRatio=10, speckleWindowSize=100, speckleRange=2,
            mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)

    def rectify(self, fl, fr):
        mLx, mLy, mRx, mRy = self.maps
        if self.reverse_maps:
            return (cv2.remap(fr, mRx, mRy, cv2.INTER_LINEAR),
                    cv2.remap(fl, mLx, mLy, cv2.INTER_LINEAR))
        if self.camera_swapped:
            fl, fr = fr, fl
        return (cv2.remap(fl, mLx, mLy, cv2.INTER_LINEAR),
                cv2.remap(fr, mRx, mRy, cv2.INTER_LINEAR))

    def compute(self, rl, rr):
        gl, gr = (cv2.resize(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY), None, fx=self.s, fy=self.s)
                  for x in (rl, rr))
        self.disp = self.sgbm.compute(gl, gr).astype(np.float32) / 16.0  # SGBM keluar x16

    # Z (cm) <-> disparity di skala peta disparity (sudah dikali s)
    def z2d(self, Z):
        return self.f * self.B / Z * self.s

    def d2z(self, d):
        return self.f * self.B / (d / self.s)

    def depth(self, u, v):
        """Z (cm) di piksel (u, v). Hanya disparity yang masuk akal (Z <= z_max) dan konsisten yang dipakai.
        Patch kecil dulu; kalau kosong, diperbesar bertahap. None kalau tidak ada yang meyakinkan."""
        ui, vi = int(u * self.s), int(v * self.s)
        dmin = max(1.0, self.z2d(self.z_max))
        for r, need in ((3, 5), (7, 12), (12, 25)):
            patch = self.disp[max(0, vi - r):vi + r + 1, max(0, ui - r):ui + r + 1]
            patch = patch[(patch > dmin) & (patch < self.num_disp - 1)]
            if len(patch) < need:
                continue
            med = np.median(patch)
            inl = patch[np.abs(patch - med) <= max(1.0, 0.1 * med)]  # buang yang menyimpang jauh
            if len(inl) >= 0.6 * need:
                return float(self.d2z(np.median(inl)))
        return None

    def xyz(self, u, v):
        """Titik 3D (X, Y, Z) dalam cm di piksel (u, v) gambar kiri ter-rectify. None kalau tidak valid."""
        Z = self.depth(u, v)
        if Z is None:
            return None
        return np.array([(u - self.cx) * Z / self.f, (v - self.cy) * Z / self.f, Z])

    def disp_color(self, size):
        """Peta disparity berwarna dengan skala tetap. Merah = dekat, biru = jauh, hitam = tidak valid."""
        valid = self.disp > 0
        vis = np.clip(self.disp / self.num_disp * 255, 0, 255).astype(np.uint8)
        vis = cv2.applyColorMap(vis, cv2.COLORMAP_JET)
        vis[~valid] = 0
        return cv2.resize(vis, size, interpolation=cv2.INTER_NEAREST)


# ---------------- helper umum ----------------
def parse_asli(items):
    asli = {}
    for it in items or []:
        k, _, v = it.partition("=")
        if k not in ASLI_KEYS:
            raise SystemExit(f"label '{k}' tidak dikenal, pilih: {', '.join(ASLI_KEYS)}")
        asli[k] = float(v)
    return asli


def text_box(img, txt, org, color, scale=0.7, thick=2):
    (tw, th), _ = cv2.getTextSize(txt, FONT, scale, thick)
    x, y = org
    cv2.rectangle(img, (x - 4, y - th - 6), (x + tw + 4, y + 6), (0, 0, 0), -1)
    cv2.putText(img, txt, (x, y), FONT, scale, color, thick, cv2.LINE_AA)


def fmt_err(val, ref):
    return f"  | asli {ref:g} -> error {abs(val - ref) / ref * 100:.1f}%" if ref else ""


def dist(a, b):
    """Jarak 3D (cm) antar dua titik; None kalau salah satunya tidak valid."""
    return None if a is None or b is None else float(np.linalg.norm(a - b))


def axis_dist(a, b, axis):
    """Selisih sepanjang satu sumbu 3D (cm); None kalau salah satu titik tidak valid."""
    return None if a is None or b is None else float(abs(a[axis] - b[axis]))


def rnd(v, n=2):
    return "" if v is None else round(v, n)


# ---------------- pelacakan titik ----------------
def track(prev, gray, pts):
    """Lacak titik yang sudah diklik (None = belum ada) dari frame prev ke gray.
    Titik yang gagal dilacak dikembalikan jadi None. Return daftar indeks titik yang hilang."""
    idx = [i for i, p in enumerate(pts) if p is not None]
    if prev is None or not idx:
        return []
    arr = np.float32([pts[i] for i in idx]).reshape(-1, 1, 2)
    params = dict(winSize=(31, 31), maxLevel=3,
                  criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    new, st, _ = cv2.calcOpticalFlowPyrLK(prev, gray, arr, None, **params)
    back, st2, _ = cv2.calcOpticalFlowPyrLK(gray, prev, new, None, **params)
    fb = np.linalg.norm((arr - back).reshape(-1, 2), axis=1)  # cek maju-mundur
    h, w = gray.shape
    lost = []
    for j, i in enumerate(idx):
        x, y = new[j, 0]
        ok = (st[j, 0] == 1 and st2[j, 0] == 1 and fb[j] < 3.0
              and np.isfinite(x) and np.isfinite(y) and 0 <= x < w and 0 <= y < h)
        if ok:
            pts[i] = (float(x), float(y))
        else:
            pts[i] = None
            lost.append(i)
    return lost


# ---------------- tampilan ----------------
def draw_results(img, pts, vals):
    for i, p in enumerate(pts):
        if p is not None:
            c = (int(round(p[0])), int(round(p[1])))
            cv2.circle(img, c, 5, (0, 0, 255), -1)
            text_box(img, str(i + 1), (c[0] + 8, c[1] - 8), GREEN, 0.5, 1)
    for key, name, a, b, color in MEAS:
        if pts[a] is None or pts[b] is None:
            continue
        pa = (int(round(pts[a][0])), int(round(pts[a][1])))
        pb = (int(round(pts[b][0])), int(round(pts[b][1])))
        if key == "lebar_objek":
            line_end = (pb[0], pa[1])
        elif key == "tinggi_objek":
            line_end = (pa[0], pb[1])
        else:
            line_end = pb
        cv2.line(img, pa, line_end, color, 2, cv2.LINE_AA)
        v = vals[key]
        txt = f"{name}: {v:.1f} cm" if v is not None else f"{name}: N/A"
        text_box(img, txt, ((pa[0] + line_end[0]) // 2 + 8,
                            (pa[1] + line_end[1]) // 2 + 18), color, 0.55, 1)


def draw_panel(img, vals, hist, ref):
    """Panel di pojok kiri atas: nilai frame ini, median seluruh frame, dan error terhadap ukuran asli."""
    lines = []
    for key, name, _, _, color in MEAS:
        cur = vals[key]
        cur_txt = f"{cur:.1f}" if cur is not None else "-"
        if hist[key]:
            med = float(np.median(hist[key]))
            lines.append((f"{name}: {cur_txt} cm (median {med:.1f}, n={len(hist[key])})"
                          + fmt_err(med, ref.get(key)), color))
        else:
            lines.append((f"{name}: {cur_txt} cm", color))
    x0, y0, lh = 10, 44, 26
    w = min(img.shape[1] - x0, max(cv2.getTextSize(t, FONT, 0.55, 2)[0][0] for t, _ in lines) + 20)
    h = lh * len(lines) + 12
    roi = img[y0:y0 + h, x0:x0 + w]
    roi[:] = cv2.addWeighted(roi, 0.3, np.zeros_like(roi), 0.7, 0)
    for i, (t, c) in enumerate(lines):
        cv2.putText(img, t, (x0 + 10, y0 + 24 + i * lh), FONT, 0.55, c, 2, cv2.LINE_AA)


def retime(path, fps):
    """Tulis ulang video dengan fps sebenarnya supaya kecepatan putarnya normal (bukan cepat)."""
    tmp = path + ".tmp.mp4"
    cap = cv2.VideoCapture(path)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    wr = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    while True:
        ok, f = cap.read()
        if not ok:
            break
        wr.write(f)
    cap.release()
    wr.release()
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--left", type=int, default=1, help="indeks kamera kiri")
    ap.add_argument("--right", type=int, default=2, help="indeks kamera kanan")
    ap.add_argument("--scale", type=float, default=0, help="skala disparity; 0 = otomatis (1 kalau lebar <= 640, selain itu 0.5)")
    ap.add_argument("--view", type=float, default=0.5, help="skala jendela tampilan")
    ap.add_argument("--asli", nargs="*", help="ukuran asli, contoh: tinggi_orang=170 lebar_objek=18")
    ap.add_argument("--out", default="hasil_ukur.mp4", help="rekaman tampilan live")
    ap.add_argument("--csv", default="hasil_manual.csv", help="file CSV hasil per frame")
    ap.add_argument("--zmin", type=float, default=80, help="jarak terdekat (cm) yang perlu dihitung; kecil = bisa lebih dekat tapi lebih berat")
    ap.add_argument("--zmax", type=float, default=500, help="jarak terjauh (cm) yang dipercaya; lebih jauh dianggap tidak valid")
    args = ap.parse_args()
    ref = parse_asli(args.asli)

    if not os.path.exists(CALIB_FILE):
        raise FileNotFoundError(f"{CALIB_FILE} belum ada, jalankan calibrate.py dulu")
    if not args.scale:  # resolusi kecil -> disparity di ukuran penuh biar tetap akurat
        args.scale = 1.0 if int(np.load(CALIB_FILE)["size"][0]) <= 640 else 0.5
    m = StereoMeasurer(CALIB_FILE, args.scale, args.zmin, args.zmax)
    print(f"skala disparity {args.scale} | numDisparities {m.num_disp}")
    if m.camera_swapped:
        print("urutan frame dibalik otomatis sesuai kalibrasi")
    print(f"f = {m.f:.1f} px | baseline = {m.B:.2f} cm | jarak terdekat yang terhitung = "
          f"{m.f * m.B * m.s / m.num_disp:.0f} cm  (benda lebih dekat dari ini jadi 'Z ?')")
    W, H = m.size
    inset_w, inset_h = max(1, W // 3), max(1, H // 3)
    inset_x, inset_y = max(0, W - inset_w - 12), max(0, min(44, H - inset_h))
    right_scale = (inset_w / W, inset_h / H)

    cams = StereoPair(args.left, args.right)
    if cams.size != m.size:
        cams.release()
        raise RuntimeError(f"resolusi kamera {cams.size} != resolusi kalibrasi {m.size}")
    print(f"mode dua kamera live: kiri={args.left}, kanan={args.right}")
    vout = cv2.VideoWriter(args.out, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    out = open(args.csv, "w", newline="")
    wcsv = csv.writer(out)
    wcsv.writerow(["frame", "tinggi_orang_cm", "Z_orang_cm", "lebar_objek_cm",
                   "tinggi_objek_cm", "Z_objek_cm"])

    hist = {k: [] for k, *_ in MEAS}
    vals = {k: None for k, *_ in MEAS}
    pts = [None] * 5        # 5 titik (x, y) di gambar kiri ter-rectify; None = belum diklik / hilang
    clicks = []             # antrean klik dari mouse
    prev_gray, gray = None, None
    paused, fps, prev_t, idx = False, 0.0, time.time(), 0
    n_written, rec_time, dt = 0, 0.0, 0.0
    hover = [None]
    rl, frame = None, None

    def on_mouse(ev, x, y, *_):
        u, v = int(x / args.view), int(y / args.view)
        if inset_x <= u < inset_x + inset_w and inset_y <= v < inset_y + inset_h:
            u = int((u - inset_x) * W / inset_w)  # mouse di inset disparity -> koordinat gambar kiri
            v = int((v - inset_y) * H / inset_h)
        else:
            if ev == cv2.EVENT_LBUTTONDOWN:
                clicks.append((min(max(u, 0), W - 1), min(max(v, 0), H - 1)))
        hover[0] = (min(max(u, 0), W - 1), min(max(v, 0), H - 1))

    def place_clicks():
        while clicks:
            p = clicks.pop(0)
            if None in pts:
                pts[pts.index(None)] = (float(p[0]), float(p[1]))

    win = "ukur stereo LIVE (klik titik di sini)"
    cv2.namedWindow(win)
    cv2.setMouseCallback(win, on_mouse)

    try:
        while True:
            new_frame = False
            if not paused or rl is None:
                fl, fr = cams.read()
                rl, rr = m.rectify(fl, fr)
                m.compute(rl, rr)
                gray = cv2.cvtColor(rl, cv2.COLOR_BGR2GRAY)
                now = time.time()
                dt = max(now - prev_t, 1e-6)
                prev_t = now
                fps = 1 / dt if fps == 0 else 0.9 * fps + 0.1 / dt
                idx += 1
                new_frame = True
                place_clicks()  # klik dibuat di frame sebelumnya -> lacak ke frame ini
                for i in track(prev_gray, gray, pts):
                    print(f"[frame {idx}] titik {i + 1} ({LABELS[i]}) hilang, klik lagi", flush=True)
                prev_gray = gray
            else:
                prev_t = time.time()  # waktu pause tidak dihitung sebagai waktu rekam
                place_clicks()

            # ---- ukur: titik -> 3D -> jarak (cm) ----
            P = [m.xyz(*p) if p is not None else None for p in pts]
            vals = {
                "tinggi_orang": dist(P[0], P[1]),
                "lebar_objek": axis_dist(P[2], P[3], 0),
                "tinggi_objek": axis_dist(P[2], P[4], 1),
            }
            if new_frame and any(v is not None for v in vals.values()):
                for k, v in vals.items():
                    if v is not None:
                        hist[k].append(v)
                zs = [p[2] for p in P[:2] if p is not None]
                wcsv.writerow([idx, rnd(vals["tinggi_orang"]), rnd(float(np.median(zs)) if zs else None, 1),
                               rnd(vals["lebar_objek"]), rnd(vals["tinggi_objek"]),
                               rnd(P[2][2] if P[2] is not None else None, 1)])

            left = rl.copy()
            right = m.disp_color((inset_w, inset_h))
            draw_results(left, pts, vals)
            if hover[0] is not None:  # Z live di posisi mouse
                hu, hv = hover[0]
                Zh = m.depth(hu, hv)
                cv2.drawMarker(left, (hu, hv), WHITE, cv2.MARKER_CROSS, 18, 2)
                hu_r, hv_r = round(hu * right_scale[0]), round(hv * right_scale[1])
                cv2.drawMarker(right, (hu_r, hv_r), WHITE, cv2.MARKER_CROSS, 8, 1)
                text_box(left, f"Z {Zh:.0f} cm" if Zh else "Z ?", (hu + 12, hv - 12), WHITE, 0.6)
            draw_panel(left, vals, hist, ref)

            state = "PAUSE" if paused else f"{fps:.1f} fps"
            if None in pts:
                nxt = pts.index(None)
                banner(left, f"{state} | klik titik {nxt + 1}/5: {LABELS[nxt]}", YELLOW)
            else:
                banner(left, f"{state} | 5 titik terpasang, mengukur", GREEN)
            banner(left, "klik di video | spasi pause | u hapus titik | r ulang | ESC selesai",
                   YELLOW, top=False, h=30, scale=0.5)
            banner(right, "DISPARITY | merah dekat, biru jauh", WHITE, h=24, scale=0.4)

            elapsed = int(rec_time)
            cv2.putText(left, f"REC {elapsed // 60:02d}:{elapsed % 60:02d}", (W - 130, 24),
                        FONT, 0.6, WHITE, 2, cv2.LINE_AA)
            if not paused and int(time.time() * 2) % 2 == 0:  # kedip tiap 0.5 s
                cv2.circle(left, (W - 148, 17), 8, RED, -1)

            frame = left.copy()
            frame[inset_y:inset_y + inset_h, inset_x:inset_x + inset_w] = right
            cv2.rectangle(frame, (inset_x, inset_y),
                          (inset_x + inset_w - 1, inset_y + inset_h - 1), WHITE, 2)
            if new_frame:  # rekam terus selama live
                vout.write(frame)
                n_written += 1
                rec_time += dt
            cv2.imshow(win, cv2.resize(frame, None, fx=args.view, fy=args.view))
            k = cv2.waitKey(1) & 0xFF
            if k == 27 or cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1:
                break
            elif k == 32:
                paused = not paused
            elif k == ord("u"):
                for i in range(4, -1, -1):
                    if pts[i] is not None:
                        pts[i] = None
                        break
            elif k == ord("r"):
                pts[:] = [None] * 5
                clicks.clear()
    finally:  # selalu tutup file, biar video tidak korup walau error / jendela ditutup
        out.close()
        vout.release()
        cams.release()
        cv2.destroyAllWindows()

    if frame is not None:
        cv2.imwrite("shot_akhir.png", frame)
    fps_real = 0.0
    if n_written >= 2 and rec_time > 0:
        fps_real = float(np.clip(n_written / rec_time, 1, 60))
        retime(args.out, fps_real)  # samakan kecepatan putar dengan fps nyata
    print(f"\nrekaman: {args.out} ({n_written} frame, {fps_real:.1f} fps, {rec_time:.0f} detik)")
    print(f"disimpan juga: {args.csv}, shot_akhir.png")
    print("RINGKASAN (median semua frame):")
    for key, name, *_ in MEAS:
        v = hist[key]
        if v:
            med = float(np.median(v))
            print(f"  {name}: {med:.1f} cm  (n={len(v)} frame)" + fmt_err(med, ref.get(key)))
        else:
            print(f"  {name}: tidak terukur")


if __name__ == "__main__":
    main()