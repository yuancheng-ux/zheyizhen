# SPDX-License-Identifier: Apache-2.0
import sys, unittest
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import temporal


class TemporalTests(unittest.TestCase):
    def test_backfill_stops_at_cut(self):
        blank = np.full((240, 480, 3), 255, np.uint8)
        frames = [(blank, [])]
        for i in range(10):
            img = blank.copy()
            cv2.putText(img, "demo", (120, 120 + i), 0, 0.6, (20, 20, 20), 2)
            frames.append((img, [(115, 109, 182, 137)] if i == 9 else []))
        result = list(temporal.recover(frames, 30))
        self.assertEqual(len(result), 11)
        self.assertEqual(result[0][1], [])
        self.assertEqual(result[1][1], [(115, 100, 182, 128)])

    def test_three_frame_flash(self):
        bg = np.full((360, 640, 3), 235, np.uint8)
        toast = bg.copy()
        cv2.putText(toast, "example", (120, 273), 0, 0.65, (60, 60, 60), 2)
        frames = [(x, []) for x in [bg, toast, toast, toast, bg]]
        self.assertEqual(
            [bool(b) for _, b in temporal.recover(frames, 30)],
            [False, True, True, True, False],
        )

    def test_no_backfill_on_unrelated_content(self):
        rng = np.random.default_rng(14)
        a, b = rng.integers(0, 256, (2, 300, 500, 3), dtype=np.uint8)
        seq = [(a, []), (b, [(120, 40, 250, 66)])]
        self.assertFalse(list(temporal.recover(seq, 30))[0][1])
