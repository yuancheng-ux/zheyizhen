# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detector as app
import redact


class DetectionTests(unittest.TestCase):
    def test_text(self):
        for text in [
            "a.b@example.com",
            "138 0013 8000",
            "138-0013-8000",
            "TOKEN=abc",
            "api_key:abc",
            "KEY=Z",
        ]:
            self.assertTrue(app.sensitive(text), text)
        for text in ["v1.2", "Release 09", "工单编号", "0099022", "KEY="]:
            self.assertFalse(app.sensitive(text), text)
        for text in [
            "QQ 号",
            "收件地址",
            "密钥",
            "TOKEN =",
            "export API_KEY=",
            "联系人",
            "微信号：",
        ]:
            self.assertTrue(app.field(text), text)

    def test_layout(self):
        blank = np.full((220, 640), 255, np.uint8)
        label = app.Box(10, 10, 90, 33, "开户姓名")
        value = app.Box(14, 53, 96, 75, "示例名")
        other = app.Box(360, 10, 433, 32, "订单号")
        masks = app.locate([label, other, value], blank)
        self.assertTrue(
            any(x <= 14 and y <= 53 and r >= 96 and b >= 75 for x, y, r, b in masks)
        )
        self.assertFalse(any(x <= 380 <= r and y <= 15 <= b for x, y, r, b in masks))

    def test_first_glyph_with_no_recognition(self):
        g = np.zeros((100, 440), np.uint8)
        cv2.putText(g, "I", (170, 52), cv2.FONT_HERSHEY_SIMPLEX, 1, 255, 2)
        masks = app.locate([app.Box(20, 27, 103, 53, "TOKEN=")], g)
        self.assertTrue(any(x <= 174 < r and y <= 44 < b for x, y, r, b in masks))

    def test_change_and_cut(self):
        blank = np.full((200, 400, 3), 255, np.uint8)
        popup = blank.copy()
        cv2.putText(popup, "email", (90, 90), 0, 1, (0, 0, 0), 2)

        def read(image, **kw):
            if image.min() < 40:
                return [
                    (
                        [[90, 60], [177, 60], [177, 99], [90, 99]],
                        "abc@example.org",
                        0.99,
                    )
                ], None
            return None, None

        s = app.Scanner(read, 30)
        self.assertFalse(s.masks(blank, 0))
        for n in (1, 2, 3):
            self.assertTrue(s.masks(popup, n))
        self.assertFalse(s.masks(blank, 4))
        self.assertEqual(s.scans, 3)


class ExportTests(unittest.TestCase):
    def test_silent_output_and_safe_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "示例 01.mp4"
            dst = Path(tmp) / "out.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=white:s=320x240:r=30",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=400",
                    "-t",
                    "0.4",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-metadata",
                    "title=PRIVATE_MARKER",
                    str(src),
                ],
                check=True,
            )
            old = src.read_bytes()

            def empty(*args, **kwargs):
                return None, None

            with self.assertRaises(FileExistsError):
                redact.redact(src, src, empty)

            def failed(*args, **kwargs):
                raise RuntimeError("OCR failed")

            with self.assertRaises(RuntimeError):
                redact.redact(src, dst, failed)
            self.assertFalse(dst.exists())
            counts = redact.redact(src, dst, empty)
            self.assertEqual(counts["frames"], 12)
            self.assertEqual(src.read_bytes(), old)
            with self.assertRaises(FileExistsError):
                redact.redact(src, dst, empty)
            info = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_format",
                        "-show_streams",
                        "-of",
                        "json",
                        str(dst),
                    ]
                )
            )
            self.assertEqual([s["codec_type"] for s in info["streams"]], ["video"])
            self.assertNotIn("PRIVATE_MARKER", str(info))
            self.assertEqual(len(list(Path(tmp).iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
