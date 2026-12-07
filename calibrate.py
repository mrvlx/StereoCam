"""Tahap 2 - kalibrasi stereo + rectification.

    python calibrate.py --sq 2.5

Output: stereo.npz, bukti_sebelum.png, bukti_rectification.png, bukti_gabungan.png.
Tambahan: error reprojection per foto, jadi foto yang jelek bisa dihapus lalu kalibrasi ulang.
"""
import argparse
import glob
import os

import cv2
import numpy as np

from common import BOARD, CALIB_DIR, CALIB_FILE, SQUARE_CM

CRIT = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 1e-5)
LINE_COLORS = [(0, 255, 0), (255, 200, 0), (0, 0, 255)]


def board_points(board, sq):
    pts = np.zeros((board[0] * board[1], 3), np.float32)
    pts[:, :2] = np.mgrid[0:board[0], 0:board[1]].T.reshape(-1, 2) * sq
    return pts


def load_pairs(board):
    lefts = sorted(glob.glob(f"{CALIB_DIR}/left_*.png"))
    rights = sorted(glob.glob(f"{CALIB_DIR}/right_*.png"))
    if len(lefts) != len(rights):
        print(f"PERINGATAN: jumlah foto kiri ({len(lefts)}) != kanan ({len(rights)})")
    pts_l, pts_r, files, size = [], [], [], None
    for fl, fr in zip(lefts, rights):
        gl = cv2.imread(fl, cv2.IMREAD_GRAYSCALE)
        gr = cv2.imread(fr, cv2.IMREAD_GRAYSCALE)
        okl, cl = cv2.findChessboardCorners(gl, board)
        okr, cr = cv2.findChessboardCorners(gr, board)
        if not (okl and okr):
            print(f"  lewati {os.path.basename(fl)} (papan tidak terdeteksi)")
            continue
        pts_l.append(cv2.cornerSubPix(gl, cl, (11, 11), (-1, -1), CRIT))
        pts_r.append(cv2.cornerSubPix(gr, cr, (11, 11), (-1, -1), CRIT))
        files.append((fl, fr))
        size = gl.shape[::-1]
    return pts_l, pts_r, files, size


def per_view_error(obj, img, rvecs, tvecs, K, d):
    errs = []
    for o, i, r, t in zip(obj, img, rvecs, tvecs):
        proj, _ = cv2.projectPoints(o, r, t, K, d)
        errs.append(cv2.norm(i, proj, cv2.NORM_L2) / np.sqrt(len(proj)))
    return np.array(errs)


def draw_lines(img, step):
    out = img.copy()
    for n, y in enumerate(range(0, out.shape[0], step)):
        cv2.line(out, (0, y), (out.shape[1], y), LINE_COLORS[n % 3], 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cb", type=int, nargs=2, default=list(BOARD), help="sudut dalam (kolom baris)")
    ap.add_argument("--sq", type=float, default=SQUARE_CM, help="sisi 1 kotak (cm)")
    args = ap.parse_args()
    board = tuple(args.cb)

    pts_l, pts_r, files, size = load_pairs(board)
    n = len(files)
    assert n >= 15, f"cuma {n} pasangan valid, minimal 15 (ideal 25-40)"
    obj = [board_points(board, args.sq)] * n
    print(f"pasangan valid: {n} | resolusi: {size}")

    # --- kalibrasi masing-masing kamera ---
    rmsL, KL, dL, rvL, tvL = cv2.calibrateCamera(obj, pts_l, size, None, None)
    rmsR, KR, dR, rvR, tvR = cv2.calibrateCamera(obj, pts_r, size, None, None)
    print(f"RMS kiri = {rmsL:.3f}px | kanan = {rmsR:.3f}px   (target < ~0.5)")

    errL = per_view_error(obj, pts_l, rvL, tvL, KL, dL)
    errR = per_view_error(obj, pts_r, rvR, tvR, KR, dR)
    worst = np.argsort(np.maximum(errL, errR))[::-1][:3]
    print("3 foto dengan error terbesar (hapus kalau > ~1px, lalu kalibrasi ulang):")
    for i in worst:
        print(f"  {os.path.basename(files[i][0])}: kiri {errL[i]:.2f}px, kanan {errR[i]:.2f}px")

    # --- kalibrasi stereo ---
    rms, KL, dL, KR, dR, R, T, _, _ = cv2.stereoCalibrate(
        obj, pts_l, pts_r, KL, dL, KR, dR, size, criteria=CRIT, flags=cv2.CALIB_FIX_INTRINSIC)
    camera_swapped = False
    if T[0, 0] > 0:
        print("urutan kamera terbalik terhadap disparity kiri-ke-kanan; membalik pasangan kalibrasi")
        camera_swapped = True
        pts_l, pts_r = pts_r, pts_l
        KL, dL, KR, dR = KR, dR, KL, dL
        files = [(fr, fl) for fl, fr in files]
        rms, KL, dL, KR, dR, R, T, _, _ = cv2.stereoCalibrate(
            obj, pts_l, pts_r, KL, dL, KR, dR, size, criteria=CRIT, flags=cv2.CALIB_FIX_INTRINSIC)
    print(f"RMS stereo = {rms:.3f}px   (target < ~1)")
    if T[0, 0] >= 0:
        raise RuntimeError("baseline tidak mengarah kiri-ke-kanan. Periksa urutan pasangan foto kalibrasi.")
    np.set_printoptions(precision=4, suppress=True)
    print("K kiri:\n", KL, "\ndistorsi kiri:", dL.ravel())
    print("K kanan:\n", KR, "\ndistorsi kanan:", dR.ravel())
    print("R:\n", R, "\nT (cm):", T.ravel())
    print(f">> BASELINE = {np.linalg.norm(T):.2f} cm  (cocokkan dengan penggaris!)")

    # --- rectification ---
    R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(
        KL, dL, KR, dR, size, R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    mLx, mLy = cv2.initUndistortRectifyMap(KL, dL, R1, P1, size, cv2.CV_32FC1)
    mRx, mRy = cv2.initUndistortRectifyMap(KR, dR, R2, P2, size, cv2.CV_32FC1)
    np.savez(CALIB_FILE, P1=P1, P2=P2, mLx=mLx, mLy=mLy, mRx=mRx, mRy=mRy,
             size=size, camera_swapped=camera_swapped)

    # bukti kuantitatif: titik yang sama harus sebaris (y sama) setelah rectification
    dy = []
    for cl, cr in zip(pts_l, pts_r):
        ul = cv2.undistortPoints(cl, KL, dL, R=R1, P=P1).reshape(-1, 2)
        ur = cv2.undistortPoints(cr, KR, dR, R=R2, P=P2).reshape(-1, 2)
        dy.append(np.abs(ul[:, 1] - ur[:, 1]))
    dy = np.concatenate(dy)
    print(f"selisih y setelah rectification: rata-rata {dy.mean():.3f}px | maks {dy.max():.3f}px")

    # bukti visual: sebelum vs sesudah, sama-sama diberi garis horizontal
    fl, fr = (cv2.imread(f) for f in files[0])
    before = draw_lines(cv2.hconcat([fl, fr]), 30)
    rl = cv2.remap(fl, mLx, mLy, cv2.INTER_LINEAR)
    rr = cv2.remap(fr, mRx, mRy, cv2.INTER_LINEAR)
    after = draw_lines(cv2.hconcat([rl, rr]), 30)
    cv2.imwrite("bukti_sebelum.png", before)
    cv2.imwrite("bukti_rectification.png", after)
    cv2.imwrite("bukti_gabungan.png", cv2.vconcat([before, after]))
    print(f"disimpan: {CALIB_FILE}, bukti_sebelum.png, bukti_rectification.png, bukti_gabungan.png")


if __name__ == "__main__":
    main()