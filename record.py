"""Tahap 3 - rekam video stereo.

    python record.py                 # ESC = stop

Preview: indikator REC berkedip, durasi, jumlah frame, dan fps nyata.
"""
import argparse
import time

import cv2

from common import FPS, RED, WHITE, YELLOW, StereoPair, banner, side_by_side


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--left", type=int, default=1)
    ap.add_argument("--right", type=int, default=2)
    ap.add_argument("--out-l", default="kiri.mp4")
    ap.add_argument("--out-r", default="kanan.mp4")
    args = ap.parse_args()

    cams = StereoPair(args.left, args.right)
    W, H = cams.size  # resolusi asli kamera, harus sama dengan foto kalibrasi
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    wl = cv2.VideoWriter(args.out_l, fourcc, FPS, (W, H))
    wr = cv2.VideoWriter(args.out_r, fourcc, FPS, (W, H))

    t0, n, elapsed = time.time(), 0, 0.0
    try:
        while True:
            fl, fr = cams.read()
            for f in (fl, fr):  # resolusi tidak boleh berubah di tengah rekaman
                if f.shape[:2] != (H, W):
                    raise RuntimeError(f"resolusi kamera berubah jadi {f.shape[1]}x{f.shape[0]}, harus {W}x{H}")
            wl.write(fl)
            wr.write(fr)
            n += 1

            elapsed = time.time() - t0
            mm, ss = divmod(int(elapsed), 60)
            real_fps = n / elapsed if elapsed > 0 else 0
            view = side_by_side(fl, fr)
            banner(view, f"     REC  {mm:02d}:{ss:02d}   |   {n} frame   |   {real_fps:.1f} fps", WHITE)
            if int(elapsed * 2) % 2 == 0:  # kedip tiap 0.5 s
                cv2.circle(view, (22, 17), 8, RED, -1)
            banner(view, "ESC = stop & simpan", YELLOW, top=False, h=28, scale=0.5)

            cv2.imshow("rekam stereo", view)
            if cv2.waitKey(1) & 0xFF == 27:
                break
    finally:
        wl.release()
        wr.release()
        cams.release()
        cv2.destroyAllWindows()
    print(f"selesai: {n} frame, {elapsed:.1f} s -> {args.out_l}, {args.out_r}")


if __name__ == "__main__":
    main()