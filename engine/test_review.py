# SPDX-License-Identifier: Apache-2.0
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review

SRC = Path(__file__).resolve().parents[1] / "dev" / "D03.mp4"


class ReviewTests(unittest.TestCase):
    def test_exact_union(self):
        builder = review.Builder()
        boxes = [(2, 2, 10, 10), (5, 5, 13, 13), (15, 15, 18, 18)]
        builder.push(0, boxes)
        tracks = builder.tracks()
        self.assertEqual(len(tracks), 2)
        expected = np.ones((20, 20), np.uint8)
        actual = expected.copy()
        for x, y, r, b in boxes:
            expected[y:b, x:r] = 0
        np.testing.assert_array_equal(review.apply_masks(actual, tracks, 0), expected)

    def test_motion_gap_and_extension(self):
        a, b = (1, 2, 11, 12), (4, 2, 14, 12)
        builder = review.Builder()
        for i, boxes in enumerate([[], [a], [b], [], [b]]):
            builder.push(i, boxes)
        first, second = builder.tracks()
        self.assertEqual((first.start, first.end, second.start), (1, 2, 4))
        self.assertFalse(first.at(3))
        extended = replace(first, start=0, end=3)
        self.assertEqual([extended.at(i) for i in range(4)], [(a,), (a,), (b,), (b,)])
        self.assertFalse(replace(first, enabled=False).at(1))
        self.assertFalse(replace(first, start=2).at(1))

    def test_cancel_and_export(self):
        meta = review.redact.probe(SRC)
        track = review.Track("manual", 1, 2, ((10, 10, 90, 65),))

        def cancel(i, n):
            if i == 4:
                raise review.Cancelled()

        with tempfile.TemporaryDirectory() as folder:
            dst = Path(folder) / "masked.mp4"
            with self.assertRaises(review.Cancelled):
                review.export(SRC, dst, meta, [track], cancel)
            self.assertFalse(list(Path(folder).iterdir()))
            with self.assertRaises(ValueError):
                review.export(SRC, dst, meta, [replace(track, enabled=False)], cancel)
            review.export(SRC, dst, meta, [track], lambda i, n: None)
            self.assertEqual(review.redact.probe(dst, True), meta)
            with self.assertRaises(FileExistsError):
                review.export(SRC, dst, meta, [track], cancel)
            cap = cv2.VideoCapture(str(dst))
            try:
                for i in range(4):
                    ok, img = cap.read()
                    self.assertTrue(ok)
                    self.assertEqual(img[20:55, 20:80].mean() < 5, i in (1, 2))
            finally:
                cap.release()


if __name__ == "__main__":
    unittest.main()
