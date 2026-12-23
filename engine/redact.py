# SPDX-License-Identifier: Apache-2.0
"""Command line entry point for opaque black redaction."""
import argparse, json, sys, subprocess
from pathlib import Path
import media
from detector import make_ocr
from pipeline import analyze

VERSION = "0.4.0"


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
    version = media.stamp(source)
    meta = media.probe(source)
    boxes, scans = analyze(source, meta, lambda *a: None, ocr)
    if media.stamp(source) != version:
        raise ValueError("源文件已变更")

    def paint(image, i):
        for x, y, r, b in boxes[i]:
            image[y:b, x:r] = 0
        return image

    media.render(source, dest, meta, paint, lambda *a: None)
    return dict(
        frames=meta[-1],
        masked_frames=sum(map(bool, boxes)),
        ocr_scans=scans,
        audio="removed",
    )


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
