# SPDX-License-Identifier: Apache-2.0
"""Opaque fills with antialiasing restricted to the outside of the original mask."""
import numpy as np

# BGR, top to bottom. Colors never depend on the concealed pixels.
STYLES = {
    "马赛克": ((160, 138, 119), (218, 204, 187)),
    "雾蓝": ((237, 225, 211), (226, 211, 194)),
    "薄荷": ((221, 234, 187), (210, 221, 159)),
    "夜幕": ((102, 79, 62), (84, 63, 47)),
    "纯黑": None,
}
DEFAULT = "马赛克"

# Anchored to the mask, independent of frame number and underlying text.
_TILES = np.random.default_rng(406).integers(0, 6, (31, 53)).astype("f") / 5


def compact(boxes):
    if len(boxes) < 2:
        return boxes
    xs, ys, rs, bs = zip(*boxes)
    x, y, r, b = min(xs), min(ys), max(rs), max(bs)
    # Avoid enclosing unrelated content when two different lines touch.
    if max((u - a) * (v - c) for a, c, u, v in boxes) >= 0.78 * (r - x) * (b - y):
        return ((x, y, r, b),)
    return boxes


def bounds(track, frame):
    boxes = compact(track.at(frame))
    if not track.auto or len(boxes) != 1:
        return boxes
    base = boxes[0]
    margin = min(4, max(1, (base[3] - base[1]) // 14))
    x, y, r, b = base
    for step in (-1, 1):
        for t in (frame + step, frame + 2 * step):
            adj = compact(track.at(t))
            if len(adj) != 1 or max(abs(a - c) for a, c in zip(base, adj[0])) > margin:
                break
            l, u, v, d = adj[0]
            x, y, r, b = min(x, l), min(y, u), max(r, v), max(b, d)
    return ((x, y, r, b),)


def draw(image, box, style):
    x, y, r, b = box
    colors = STYLES[style]
    if not colors:
        image[y:b, x:r] = 0
        return
    height, width = image.shape[:2]
    radius = min(16, max(2, round(min(b - y, r - x) * 0.23)))
    pad = int(np.ceil(radius * 0.30 + 0.5))
    left, top = max(0, x - pad), max(0, y - pad)
    right, bottom = min(width, r + pad), min(height, b + pad)
    patch = image[top:bottom, left:right]
    yy, xx = np.ogrid[top:bottom, left:right]
    dx = np.maximum(0, np.maximum(x - pad + radius - xx, xx - (r + pad - 1 - radius)))
    dy = np.maximum(0, np.maximum(y - pad + radius - yy, yy - (b + pad - 1 - radius)))
    alpha = np.clip(radius + 0.5 - np.hypot(dx.astype("f"), dy.astype("f")), 0, 1)
    alpha[y - top : b - top, x - left : r - left] = 1
    if style == "马赛克":
        cell = max(4, round(min(height, width) / 64))
        u = ((xx - x + cell // 2) // cell) % _TILES.shape[1]
        v = ((yy - y + cell // 2) // cell) % _TILES.shape[0]
        start, end = np.asarray(colors, dtype="f")
        fill = start + (end - start) * _TILES[v, u, None]
    else:
        fill = np.linspace(*colors, bottom - top, dtype="f")[:, None, :]
    patch[:] = np.rint(fill * alpha[:, :, None] + patch * (1 - alpha[:, :, None]))
