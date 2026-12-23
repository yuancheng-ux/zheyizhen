# SPDX-License-Identifier: Apache-2.0
"""Shared video input, output validation and no-overwrite publication."""
import json, os, subprocess, tempfile
from pathlib import Path
from fractions import Fraction
import cv2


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
    streams = json.loads(
        subprocess.check_output(
            cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    )["streams"]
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


def stamp(src):
    s = Path(src).stat()
    return (s.st_size, s.st_mtime_ns)


def render(src, dest, meta, paint, progress):
    src = Path(src).resolve()
    dest = Path(dest).absolute()
    if dest.suffix.lower() != ".mp4":
        raise ValueError("输出文件须为 MP4")
    if dest.exists() or dest.is_symlink() or src == dest.resolve():
        raise FileExistsError("请使用新文件名，不能覆盖原片或已有文件")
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
                        pipe.stdin.write(paint(img, i).tobytes())
                    if cap.read()[0]:
                        raise ValueError("帧数不一致")
                finally:
                    pipe.stdin.close()
            if pipe.returncode or probe(tmp, True) != meta or stamp(src) != before:
                raise RuntimeError("输出校验失败或原片已变更")
            progress(n, n)
            if os.name == "nt":
                os.rename(tmp, dest)
            else:
                os.link(tmp, dest)
        finally:
            cap.release()
    return dest
