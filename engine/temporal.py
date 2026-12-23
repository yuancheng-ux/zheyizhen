# SPDX-License-Identifier: Apache-2.0
"""Bounded lookback for compressed screen recordings. No OCR strings retained."""
from collections import deque
import cv2
import numpy as np


def present(box, boxes):
    x, y, r, b = box
    return any(
        2 * l <= x + r < 2 * u and 2 * t <= y + b < 2 * v for l, t, u, v in boxes
    )


def flash(before, current, after):
    """Short-lived, isolated text strokes on an otherwise stationary panel."""
    h, w = current.shape
    diff = cv2.absdiff(before, current)
    if np.count_nonzero(diff > 38) > 0.04 * w * h:
        return []
    delta = (
        (diff > 38)
        & (cv2.absdiff(after, current) > 38)
        & (cv2.absdiff(after, before) < 22)
    )
    if delta.sum() < 35:
        return []
    merged = cv2.dilate(delta.astype("uint8"), np.ones((4, 10), np.uint8))
    contours, _ = cv2.findContours(merged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for x, y, a, b in map(cv2.boundingRect, contours):
        if not (7 <= b <= h * 0.12 and max(48, 3 * b) < a < 0.75 * w):
            continue
        region = delta[y : y + b, x : x + a]
        if not 0.07 < region.mean() < 0.64:
            continue
        # Reject progress lines and changing rulers.
        if np.count_nonzero(region.any(axis=1)) < 5:
            continue
        if (
            before[y : y + b, x : x + a].std() > 17
            or after[y : y + b, x : x + a].std() > 17
        ):
            continue
        pad = max(5, b // 2)
        boxes.append(
            (max(0, x - pad), max(0, y - pad), min(w, x + a + pad), min(h, y + b + pad))
        )
    return boxes


def recover(frames, fps):
    """Yield frame boxes in order, buffering at most 24 MiB of gray frames."""
    pending = deque()
    for i, (img, detected) in enumerate(frames):
        h, w = img.shape[:2]
        boxes = list(detected)
        if min(h, w) > 540:
            yield i, boxes
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        limit = min(max(3, round(float(fps) * 1.2)), max(2, 24 * 1024**2 // gray.size))
        for box in detected:
            x, y, r, b = box
            if not pending or present(box, pending[-1][2]):
                continue
            patch = gray[y:b, x:r]
            if patch.std() < 12:
                continue
            # Follow the original patch through small scrolls, never a chain of
            # successively weaker matches. Stop at cuts or existing detections.
            px, py = x, y
            for _, old, prior in reversed(pending):
                left, top = max(0, px - 5), max(0, py - 5)
                area = old[top : py + b - y + 5, left : px + r - x + 5]
                _, score, _, (u, v) = cv2.minMaxLoc(
                    cv2.matchTemplate(area, patch, cv2.TM_CCOEFF_NORMED)
                )
                if score < 0.65:
                    break
                px, py = left + u, top + v
                match = (px, py, px + r - x, py + b - y)
                if present(match, prior):
                    break
                prior.append(match)
        # Detect flashes after the screen returns to its earlier state.
        if pending and np.count_nonzero(cv2.absdiff(gray, pending[-1][1]) > 38) >= 35:
            for length in range(1, min(len(pending), round(float(fps) * 0.25) + 1)):
                before = pending[-length - 1][1]
                if cv2.absdiff(gray, before).mean() > 5:
                    continue
                for box in flash(before, pending[-length][1], gray):
                    x, y, r, b = box
                    if any(present(box, pending[-j][2]) for j in range(1, length + 1)):
                        continue
                    if all(
                        np.count_nonzero(
                            cv2.absdiff(before[y:b, x:r], pending[-j][1][y:b, x:r]) > 38
                        )
                        > 30
                        for j in range(1, length + 1)
                    ):
                        for j in range(1, length + 1):
                            pending[-j][2].append(box)
        pending.append((i, gray, boxes))
        if len(pending) > limit:
            idx, _, result = pending.popleft()
            yield idx, result
    for idx, _, result in pending:
        yield idx, result
