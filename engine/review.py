# SPDX-License-Identifier: Apache-2.0
"""Frame-exact mask tracks, review operations and silent video export."""
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import redact
import finish


class Cancelled(Exception):
    pass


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


def stamp(src):
    s = Path(src).stat()
    return (s.st_size, s.st_mtime_ns)


def scan(src, meta, progress):
    _, _, fps, n = meta
    scan = redact.Scanner(redact.make_ocr(), fps)
    cap = cv2.VideoCapture(str(src))
    builder = Builder()
    try:
        for i in range(n):
            progress(i, n)
            ok, img = cap.read()
            if not ok:
                raise ValueError("解码失败，未替换已有遮罩")
            builder.push(i, scan.masks(img, i))
        progress(n, n)
        return builder.tracks()
    finally:
        cap.release()


def export(src, dest, meta, tracks, progress, style="纯黑"):
    src = Path(src).resolve()
    dest = Path(dest).absolute()
    if dest.suffix.lower() != ".mp4":
        raise ValueError("输出文件须为 MP4")
    if dest.exists() or dest.is_symlink() or src == dest.resolve():
        raise FileExistsError("请使用新文件名，不能覆盖原片或已有文件")
    if not any(t.enabled for t in tracks):
        raise ValueError("至少启用一条遮罩")
    before = stamp(src)
    w, h, fps, n = meta
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / "render.mp4"
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{w}x{h}",
            "-r",
            str(fps),
            "-i",
            "pipe:0",
            "-an",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(tmp),
        ]
        cap = cv2.VideoCapture(str(src))
        try:
            with subprocess.Popen(
                args,
                stdin=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as pipe:
                try:
                    for i in range(n):
                        progress(i, n)
                        ok, img = cap.read()
                        if not ok or img.shape[:2] != (h, w):
                            raise ValueError("无法读取视频帧")
                        pipe.stdin.write(apply_masks(img, tracks, i, style).tobytes())
                    if cap.read()[0]:
                        raise ValueError("帧数不一致")
                finally:
                    pipe.stdin.close()
            if (
                pipe.returncode
                or redact.probe(tmp, True) != meta
                or stamp(src) != before
            ):
                raise RuntimeError("输出校验失败或原片已变更")
            progress(n, n)
            if os.name == "nt":
                os.rename(tmp, dest)
            else:
                os.link(tmp, dest)
        finally:
            cap.release()
    return dest
