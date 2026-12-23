# SPDX-License-Identifier: Apache-2.0
"""Offline analysis, with bounded frame history and no decoded-frame cache."""
import cv2
import detector
from temporal import recover


class Cancelled(Exception):
    pass


def analyze(src, meta, progress, ocr=None):
    _, _, fps, n = meta
    scanner = detector.Scanner(ocr if ocr is not None else detector.make_ocr(), fps)
    cap = cv2.VideoCapture(str(src))

    def frames():
        for i in range(n):
            progress(i, n)
            ok, img = cap.read()
            if not ok:
                raise ValueError("解码失败，未替换已有遮罩")
            yield img, scanner.masks(img, i)

    try:
        result = [boxes for _, boxes in recover(frames(), fps)]
        progress(n, n)
        return result, scanner.scans
    finally:
        cap.release()


def scan(src, meta, progress):
    from review import Builder

    boxes, _ = analyze(src, meta, progress)
    builder = Builder()
    for i, rects in enumerate(boxes):
        builder.push(i, rects)
    return builder.tracks()
