"""Konfigurasi & utilitas bersama untuk semua tahap stereo (capture, calibrate, record, measure)."""
import os

import cv2
import numpy as np

# ---------------- konfigurasi ----------------
FRAME_W, FRAME_H, FPS = 1280, 720, 30
BOARD = (9, 6)        # jumlah sudut DALAM chessboard (kolom, baris)
SQUARE_CM = 2.5       # sisi 1 kotak dalam cm -> ukur pakai penggaris
CALIB_DIR = "calib"
CALIB_FILE = "stereo.npz"

# warna (BGR)
GREEN = (80, 220, 80)
RED = (60, 60, 230)
YELLOW = (0, 220, 255)
CYAN = (255, 200, 0)
WHITE = (255, 255, 255)
DARK = (30, 30, 30)


class StereoPair:
    """Dua kamera USB dibungkus jadi satu objek."""

    def __init__(self, left=1, right=2):
        self.left = self._open(left)
        self.right = self._open(right)
        # resolusi asli dari kamera (driver bisa menolak 1280x720, mis. kamera lab cuma 640x480)
        fl, fr = self.read()
        if fl.shape != fr.shape:
            raise RuntimeError(f"resolusi kiri {fl.shape[1]}x{fl.shape[0]} != kanan {fr.shape[1]}x{fr.shape[0]}")
        self.size = (fl.shape[1], fl.shape[0])
        print(f"resolusi kamera: {self.size[0]}x{self.size[1]}")

    @staticmethod
    def _open(idx):
        backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
        cap = cv2.VideoCapture(idx, backend)
        if not cap.isOpened():
            raise IOError(f"kamera {idx} tidak bisa dibuka")
        settings = {
            cv2.CAP_PROP_FOURCC: cv2.VideoWriter_fourcc(*"MJPG"),  # biar 720p lancar lewat USB
            cv2.CAP_PROP_FRAME_WIDTH: FRAME_W,
            cv2.CAP_PROP_FRAME_HEIGHT: FRAME_H,
            cv2.CAP_PROP_FPS: FPS,
            cv2.CAP_PROP_AUTOFOCUS: 0,  # fokus wajib tetap; cek di driver kalau tidak ngaruh
        }
        for prop, val in settings.items():
            cap.set(prop, val)
        return cap

    def read(self):
        # grab dua-duanya dulu supaya selisih waktu antar kamera minimal
        self.left.grab()
        self.right.grab()
        okl, fl = self.left.retrieve()
        okr, fr = self.right.retrieve()
        if not (okl and okr):
            raise RuntimeError("gagal membaca frame dari salah satu kamera")
        return fl, fr

    def release(self):
        self.left.release()
        self.right.release()


# ---------------- helper tampilan ----------------
def banner(img, text, color=GREEN, top=True, h=34, scale=0.6):
    """Strip gelap semi-transparan + teks, di atas atau bawah frame."""
    y0 = 0 if top else img.shape[0] - h
    overlay = img.copy()
    cv2.rectangle(overlay, (0, y0), (img.shape[1], y0 + h), DARK, -1)
    cv2.addWeighted(overlay, 0.65, img, 0.35, 0, img)
    cv2.putText(img, text, (10, y0 + h - 11), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2, cv2.LINE_AA)
    return img


def side_by_side(fl, fr, scale=0.5, names=("KIRI", "KANAN")):
    """Gabung kiri-kanan dengan pemisah putih dan label nama kamera di pojok kanan atas."""
    l = cv2.resize(fl, None, fx=scale, fy=scale)
    r = cv2.resize(fr, None, fx=scale, fy=scale)
    for img, name in ((l, names[0]), (r, names[1])):
        (tw, _), _ = cv2.getTextSize(name, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.putText(img, name, (img.shape[1] - tw - 10, img.shape[0] - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, YELLOW, 2, cv2.LINE_AA)
    gap = np.full((l.shape[0], 6, 3), 255, np.uint8)
    return cv2.hconcat([l, gap, r])