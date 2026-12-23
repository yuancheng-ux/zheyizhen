# SPDX-License-Identifier: Apache-2.0
"""Immutable mask tracks and shared preview/export rendering."""
from dataclasses import dataclass
import finish
import media
from media import stamp


@dataclass(frozen=True)
class Track:
    label: str
    start: int
    end: int
    boxes: tuple
    origin: int = 0
    auto: bool = False
    enabled: bool = True

    def at(self, frame):
        if not self.enabled or not self.start <= frame <= self.end:
            return ()
        if not self.auto:
            return self.boxes
        # Extending a track freezes its nearest endpoint.
        return self.boxes[max(0, min(frame - self.origin, len(self.boxes) - 1))]


def overlap(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if min(w, h) <= 0:
        return 0
    return w * h / min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))


def group(rects):
    # Preserve the exact pixels of the scanner. Group only for selection.
    groups = []
    for r in rects:
        if r[0] >= r[2] or r[1] >= r[3]:
            continue
        joined = [r]
        keep = []
        for g in groups:
            if any(overlap(r, x) > 0.2 for x in g):
                joined.extend(g)
            else:
                keep.append(g)
        groups = keep + [tuple(joined)]
    return groups


class Builder:
    def __init__(self):
        self.rows = []
        self.active = {}

    def push(self, frame, rects):
        groups = group(rects)
        matches = []
        for i, old in self.active.items():
            for j, new in enumerate(groups):
                score = max(overlap(a, b) for a in old for b in new)
                if score > 0.35:
                    matches.append((score, i, j))
        used = {}
        taken = set()
        for _, i, j in sorted(matches, reverse=True):
            if i not in taken and j not in used:
                used[j] = i
                taken.add(i)
        self.active = {}
        for j, g in enumerate(groups):
            if j not in used:
                used[j] = len(self.rows)
                self.rows.append((frame, []))
            idx = used[j]
            self.rows[idx][1].append(g)
            self.active[idx] = g

    def tracks(self):
        return [
            Track(f"自动 {i+1:02}", a, a + len(g) - 1, tuple(g), a, True)
            for i, (a, g) in enumerate(self.rows)
        ]


def apply_masks(image, tracks, frame, style="纯黑"):
    for track in tracks:
        boxes = track.at(frame) if style == "纯黑" else finish.bounds(track, frame)
        for box in boxes:
            finish.draw(image, box, style)
    return image


def export(src, dest, meta, tracks, progress, style="纯黑"):
    if not any(t.enabled for t in tracks):
        raise ValueError("至少启用一条遮罩")
    return media.render(
        src, dest, meta, lambda img, i: apply_masks(img, tracks, i, style), progress
    )
