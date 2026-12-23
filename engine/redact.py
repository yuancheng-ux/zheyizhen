# SPDX-License-Identifier: Apache-2.0
"""Offline Chinese screen recording redactor. No benchmark data required."""
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
from fractions import Fraction

import cv2
import numpy as np

VERSION = "0.1.0"
LABEL = re.compile(
    r"(?:.{0,4}(?:姓名|联系人|收件人|收货人|昵称|微信号?|QQ号?|电子邮件|邮箱|手机号?|电话|地址|账号|帐号|身份证号?码?|证件号?码?|银行卡号?|密码|密钥|通讯录|号码|证件|凭据)|"
    r"(?:export)?(?:accesskey(?:id|secret)?|apikey|secretkey|token|accesstoken|secret|key|password|passwd|pwd|email|mail|phoneno|phone|username|wechat|idcard|address))[:=]*$",
    re.I,
)
ASSIGN = re.compile(
    r"^(?:export)?(?:accesskey(?:id|secret)?|apikey|secretkey|(?:access)?token|secret|key|password|passwd|pwd|email|mail|密钥|密码)[:=]",
    re.I,
)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?86)?1[3-9]\d{9}(?!\d)")
CREDENTIAL = re.compile(
    r"(?:LTA[Il1]|AKID)[a-zA-Z0-9]{16,40}|(?:ghp_|sk_live_)[a-zA-Z0-9]{12,}"
)
ID = re.compile(r"(?<!\d)\d{17}[\dxX](?!\d)")


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    r: int
    b: int
    text: str = ""

    @property
    def h(self):
        return max(1, self.b - self.y)

    @property
    def cy(self):
        return (self.y + self.b) / 2

    def pad(self, p, w, h):
        return (
            max(0, self.x - p),
            max(0, self.y - p),
            min(w, self.r + p),
            min(h, self.b + p),
        )


def clean(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def field(text):
    return bool(LABEL.fullmatch(re.sub("[_-]", "", clean(text))))


def sensitive(text):
    s = clean(text)
    digits = s.replace("-", "")
    return bool(
        EMAIL.search(s)
        or PHONE.search(digits)
        or ID.search(digits)
        or CREDENTIAL.search(s)
        or ASSIGN.match(s.replace("_", ""))
        and not field(s)
    )


def boxes_from_ocr(ocr, frame):
    result, _ = ocr(frame, use_cls=False)
    for corners, text, _ in result or []:
        xs, ys = zip(*corners)
        yield Box(int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)), text)


def edge_groups(edges, x, y, r, b, scale):
    """Cluster ink horizontally, rejecting borders and isolated noise."""
    h, w = edges.shape
    x, y, r, b = max(x, 0), max(y, 0), min(w, r), min(h, b)
    if x >= r or y >= b:
        return []
    patch = edges[y:b, x:r]
    cols = np.flatnonzero(np.count_nonzero(patch, axis=0) >= 2)
    if not len(cols):
        return []
    groups = []
    for run in np.split(cols, np.where(np.diff(cols) > max(6, scale * 0.8))[0] + 1):
        l, u = int(run[0]), int(run[-1]) + 1
        ys = np.flatnonzero(patch[:, l:u].any(axis=1))
        if u - l < 3 or len(ys) < 4:
            continue
        groups.append(Box(x + l, y + int(ys[0]), x + u, y + int(ys[-1]) + 1))
    return groups


def locate(words, gray):
    """Bind labels to values by reading order and local line geometry."""
    h, w = gray.shape
    edges = cv2.Canny(gray, 45, 115)
    masks = set()

    def add(box):
        masks.add(box.pad(max(5, round(box.h * 0.29)), w, h))

    for a in words:
        if not field(a.text):
            if sensitive(a.text):
                add(a)
            continue
        scale = a.h
        # Prefer a nearby value directly below a label in a stacked form.
        below = sorted(
            (
                v
                for v in words
                if 0.45 * scale < v.cy - a.b < 2.4 * scale
                and abs(v.x - a.x) < 1.3 * scale
                and not field(v.text)
            ),
            key=lambda v: v.y,
        )
        right = sorted(
            (
                v
                for v in words
                if v.x >= a.r - 2 and abs(v.cy - a.cy) < 0.55 * max(scale, v.h)
            ),
            key=lambda v: v.x,
        )
        same = (
            right[0]
            if right and not field(right[0].text) and right[0].x - a.r < 12 * scale
            else None
        )
        if below and (
            not same or (below[0].y - a.b < scale and same.x - a.r > 5 * scale)
        ):
            val = below[0]
            add(val)
            continue
        # A label alone is enough to arm the row. Recover short typed
        # fragments and low-contrast values even when recognition is empty.
        start = a.r + max(2, int(0.14 * scale))
        groups = edge_groups(
            edges, start, int(a.cy - 0.73 * scale), w, int(a.cy + 0.73 * scale), scale
        )
        groups = [
            b for b in groups if b.x - a.r < 12 * scale and b.r > a.r + 0.35 * scale
        ]
        if same:
            add(same)
        if groups and not (
            right and field(right[0].text) and right[0].x <= groups[0].x + scale
        ):
            first = groups[0]
            if not same or first.x <= same.r:
                add(first)
                end = first.r
                for g in groups[1:]:
                    if g.x - end > 1.5 * scale:
                        break
                    add(g)
                    end = g.r
        if not same and not groups:
            # Unrecognized first glyph beneath a stacked label.
            band = edge_groups(
                edges,
                a.x - 4,
                a.b + 2,
                min(w, a.x + 13 * scale),
                int(a.b + 1.95 * scale),
                scale,
            )
            if (
                band
                and abs(band[0].x - a.x) < scale
                and not any(
                    field(q.text)
                    and abs(q.cy - band[0].cy) < 0.6 * scale
                    and abs(q.x - a.x) < scale
                    for q in words
                )
            ):
                add(band[0])
    return sorted(masks)


def changed(prev, gray):
    if prev is None:
        return True
    diff = cv2.absdiff(prev, gray)
    # A few strokes suffice. Ignore isolated encoder noise and tiny
    # horizontal progress ticks, never average a popup over the full screen.
    delta = cv2.threshold(diff, 30, 255, cv2.THRESH_BINARY)[1]
    if cv2.countNonZero(delta) < 20:
        return False
    merged = cv2.dilate(delta, np.ones((3, 5), np.uint8))
    contours, _ = cv2.findContours(merged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return any(
        w >= 5 and h >= 9 and w * h >= 65
        for x, y, w, h in map(cv2.boundingRect, contours)
    )


def follow(reference, gray, box):
    """Reacquire an actual text patch; never persist solely on elapsed time."""
    x, y, r, b = box
    patch = reference[y:b, x:r]
    if patch.size < 80 or patch.std() < 12:
        return None
    radius = min(40, max(10, (b - y) // 2))
    left, top = max(0, x - radius), max(0, y - radius)
    area = gray[top : b + radius, left : r + radius]
    match = cv2.matchTemplate(area, patch, cv2.TM_CCOEFF_NORMED)
    _, score, _, (u, v) = cv2.minMaxLoc(match)
    if score < 0.86:
        return None
    return (left + u, top + v, left + u + r - x, top + v + b - y)


class Scanner:
    def __init__(self, ocr, fps):
        self.ocr = ocr
        self.gray = None
        self.words = []
        self.last = -100000
        self.refresh = max(1, round(fps * 0.5))
        self.scans = 0
        self.prev = None
        self.tracks = {}
        self.limit = max(1, round(fps * 0.35))

    def masks(self, frame, index):
        g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if index - self.last >= self.refresh or changed(self.gray, g):
            # Rebuild from the current frame, without carrying old boxes
            # through a scene change. Never cache a rendered frame.
            self.words = list(boxes_from_ocr(self.ocr, frame))
            self.last = index
            self.gray = g
            self.scans += 1
        current = {box: 0 for box in locate(self.words, g)}
        for old, age in self.tracks.items():
            if age >= self.limit:
                continue
            # A fresh OCR box on this line supersedes the previous one.
            cx, cy = (old[0] + old[2]) / 2, (old[1] + old[3]) / 2
            if any(x <= cx < r and y <= cy < b for x, y, r, b in current):
                continue
            match = follow(self.prev, g, old)
            if match:
                current[match] = age + 1
        self.tracks = current
        self.prev = g
        return sorted(current)


def probe(path, output=False):
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,nb_frames,color_transfer:stream_side_data=rotation",
        "-of",
        "json",
        str(path),
    ]
    streams = json.loads(subprocess.check_output(cmd))["streams"]
    video = [s for s in streams if s["codec_type"] == "video"]
    if len(video) != 1 or (output and len(streams) != 1):
        raise ValueError("要求单一视频流，输出只能含视频")
    s = video[0]
    if (
        s["codec_name"] != "h264"
        or s.get("color_transfer") in ("smpte2084", "arib-std-b67")
        or any(i.get("rotation") for i in s.get("side_data_list", []))
    ):
        raise ValueError("仅支持未旋转的 SDR H.264 视频")
    w, h = s["width"], s["height"]
    fps = Fraction(s["avg_frame_rate"])
    if (
        fps != Fraction(s["r_frame_rate"])
        or not 1 <= fps <= 60
        or w * h > 1920 * 1080
        or (w % 2 or h % 2)
    ):
        raise ValueError("要求恒定帧率 1–60 fps、偶数宽高、最多 1080p 像素")
    frames = int(s.get("nb_frames", 0))
    if not frames or frames / fps > 300:
        raise ValueError("需提供有帧数信息且不超过 5 分钟的视频")
    return w, h, fps, frames


def redact(source, dest, ocr):
    source = Path(source).resolve()
    dest = Path(dest).absolute()
    if (
        not source.is_file()
        or source.suffix.lower() != ".mp4"
        or dest.suffix.lower() != ".mp4"
    ):
        raise ValueError("输入输出均需为 MP4")
    if dest.exists() or dest.is_symlink() or source == dest.resolve():
        raise FileExistsError("请提供新的输出文件名，禁止覆盖")
    meta = probe(source)
    w, h, fps, n = meta
    dest.parent.mkdir(parents=True, exist_ok=True)
    scanner = Scanner(ocr, fps)
    masked = 0
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / "masked.mp4"
        cmd = [
            "ffmpeg",
            "-loglevel",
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
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            "-movflags",
            "+faststart",
            str(tmp),
        ]
        cap = cv2.VideoCapture(str(source))
        try:
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
                try:
                    for i in range(n):
                        ok, frame = cap.read()
                        if not ok or frame.shape[:2] != (h, w):
                            raise ValueError("源文件解码不完整")
                        boxes = scanner.masks(frame, i)
                        masked += bool(boxes)
                        for x, y, r, b in boxes:
                            frame[y:b, x:r] = 0
                        enc.stdin.write(frame.tobytes())
                    if cap.read()[0]:
                        raise ValueError("源文件帧数不一致")
                finally:
                    enc.stdin.close()
            if enc.returncode or probe(tmp, True) != meta:
                raise RuntimeError("输出校验失败")
        finally:
            cap.release()
        # Install without overwriting any file created while processing.
        if os.name == "nt":
            os.rename(tmp, dest)
        else:
            os.link(tmp, dest)
    return dict(
        frames=n, masked_frames=masked, ocr_scans=scanner.scans, audio="removed"
    )


def make_ocr():
    from rapidocr_onnxruntime import RapidOCR

    cv2.setNumThreads(2)
    return RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="遮一帧 v" + VERSION + " · 本地实心打码，输出静音，分享前请逐帧复核"
    )
    ap.add_argument("source", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    args = ap.parse_args()
    out = args.output or args.source.with_suffix(".masked.mp4")
    print("本地处理，移除音轨。自动检测可能漏遮或误遮，导出后请复核。", file=sys.stderr)
    try:
        print(json.dumps(redact(args.source, out, make_ocr())))
    except (
        OSError,
        ValueError,
        RuntimeError,
        subprocess.SubprocessError,
        ZeroDivisionError,
    ) as exc:
        sys.exit(str(exc))
