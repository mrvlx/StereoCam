"""Tahap 1 - ambil foto chessboard dari dua kamera.

    python capture.py                # s = simpan, ESC = selesai

Preview: border hijau/merah (papan terdeteksi di kedua kamera atau belum),
overlay hijau = area kamera kiri yang sudah pernah ketutup papan (usahakan merata
sampai pojok), progress bar menuju target jumlah foto, kedip putih tiap tersimpan.
"""
import argparse
import glob
import os

import cv2
import numpy as np

from common import BOARD, CALIB_DIR, GREEN, RED, YELLOW, StereoPair, banner, side_by_side

TARGET = 25  # ideal 25-40 pasangan
PREVIEW_FLAGS = cv2.CALIB_CB_ADAPTIVE_THRESH + cv2.CALIB_CB_NORMALIZE_IMAGE + cv2.CALIB_CB_FAST_CHECK


def detect_small(frame, board):
    """Deteksi buat preview. Resolusi <= 640 pakai ukuran penuh biar papan agak jauh tetap kebaca."""
    k = 1.0 if frame.shape[1] <= 640 else 0.5
    g = cv2.cvtColor(cv2.resize(frame, None, fx=k, fy=k), cv2.COLOR_BGR2GRAY)
    ok, c = cv2.findChessboardCorners(g, board, flags=PREVIEW_FLAGS)
    return ok, (c / k if ok else c)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--left", type=int, default=1)
    ap.add_argument("--right", type=int, default=2)
    ap.add_argument("--cb", type=int, nargs=2, default=list(BOARD), help="sudut dalam (kolom baris)")
    args = ap.parse_args()
    board = tuple(args.cb)

    cams = StereoPair(args.left, args.right)
    os.makedirs(CALIB_DIR, exist_ok=True)
    saved = len(glob.glob(f"{CALIB_DIR}/left_*.png"))
    coverage = np.zeros((cams.size[1], cams.size[0]), np.uint8)
    found, corners = (False, False), (None, None)
    frame_no, flash = 0, 0

    try:
        while True:
            fl, fr = cams.read()
            if frame_no % 3 == 0:  # deteksi tiap 3 frame -> preview tetap lancar
                (okl, cl), (okr, cr) = detect_small(fl, board), detect_small(fr, board)
                found, corners = (okl, okr), (cl, cr)
            frame_no += 1

            vl, vr = fl.copy(), fr.copy()
            tint = np.zeros_like(vl)
            tint[coverage > 0] = (0, 150, 0)
            vl = cv2.addWeighted(vl, 1.0, tint, 0.4, 0)
            for img, ok, c in ((vl, found[0], corners[0]), (vr, found[1], corners[1])):
                if ok:
                    cv2.drawChessboardCorners(img, board, c, ok)

            both = all(found)
            view = side_by_side(vl, vr)
            h, w = view.shape[:2]
            cv2.rectangle(view, (0, 0), (w - 1, h - 1), GREEN if both else RED, 4)

            # progress bar jumlah foto
            frac = min(saved / TARGET, 1.0)
            cv2.rectangle(view, (0, h - 8), (w, h), (60, 60, 60), -1)
            cv2.rectangle(view, (0, h - 8), (int(w * frac), h), GREEN if frac >= 1 else YELLOW, -1)

            cov_pct = coverage.mean() / 255 * 100
            status = f"L:{'OK' if found[0] else '--'}  R:{'OK' if found[1] else '--'}  |  " \
                     f"foto {saved}/{TARGET}  |  cakupan {cov_pct:.0f}%  |  s=simpan  ESC=selesai"
            banner(view, status, GREEN if both else RED)

            if flash > 0:  # efek "jepret"
                view = cv2.addWeighted(view, 0.5, np.full_like(view, 255), 0.5, 0)
                flash -= 1

            cv2.imshow("capture chessboard", view)
            k = cv2.waitKey(1) & 0xFF

            if k == ord("s"):
                # cek ulang di resolusi penuh sebelum disimpan
                gl, gr = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in (fl, fr))
                okl, cl = cv2.findChessboardCorners(gl, board)
                okr, _ = cv2.findChessboardCorners(gr, board)
                if okl and okr:
                    cv2.imwrite(f"{CALIB_DIR}/left_{saved:02d}.png", fl)
                    cv2.imwrite(f"{CALIB_DIR}/right_{saved:02d}.png", fr)
                    hull = cv2.convexHull(cl.reshape(-1, 2).astype(np.int32))
                    cv2.fillConvexPoly(coverage, hull, 255)
                    saved += 1
                    flash = 3
                    print(f"tersimpan pasangan #{saved}")
                else:
                    print("papan belum jelas di kedua kamera, coba lagi")
            elif k == 27:
                break
    finally:
        cams.release()
        cv2.destroyAllWindows()
    print(f"total {saved} pasangan di folder '{CALIB_DIR}/'")


if __name__ == "__main__":
    main()