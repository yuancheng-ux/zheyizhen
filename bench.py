# SPDX-License-Identifier: Apache-2.0
"""Opaque-mask pilot. No audit or OCR dependency."""
import argparse, csv, json, math
from pathlib import Path
from collections import defaultdict
from xml.etree import ElementTree as ET
import cv2
import numpy as np


def tracks(xml, n):
    # CVAT for video 1.1, axis-aligned boxes, one track per event.
    perframe = [[] for _ in range(n)]
    ids = set()
    for tr in ET.parse(xml).iter("track"):
        role = tr.attrib["label"]
        if role not in {"target", "control"}:
            continue
        key = tr.attrib["id"]
        if key in ids:
            raise ValueError("Duplicate track")
        ids.add(key)
        boxes = sorted(tr.findall("box"), key=lambda b: int(b.get("frame")))
        if not boxes:
            raise ValueError("Missing boxes")

        def coords(b):
            if float(b.get("rotation", "0")) != 0:
                raise ValueError("Rotated box unsupported")
            return np.array([float(b.attrib[k]) for k in ("xtl", "ytl", "xbr", "ybr")])

        for i, b in enumerate(boxes):
            if b.get("outside", "0") == "1":
                continue
            if b.get("occluded", "0") == "1":
                raise ValueError("Split occlusions before scoring")
            a = int(b.get("frame"))
            start = coords(b)
            nxt = boxes[i + 1] if i + 1 < len(boxes) else None
            end = int(nxt.get("frame")) if nxt is not None else n
            if not 0 <= a < end <= n:
                raise ValueError("Bad frame range")
            delta = (
                coords(nxt) - start
                if nxt is not None and nxt.get("outside", "0") != "1"
                else np.zeros(4)
            )
            for t in range(a, end):
                perframe[t].append(
                    (
                        key,
                        role,
                        tuple(
                            np.rint(start + delta * ((t - a) / (end - a))).astype(int)
                        ),
                    )
                )
    return perframe


def coverage(src, out, box):
    x, y, r, b = box
    if not (0 <= x < r <= src.shape[1] and 0 <= y < b <= src.shape[0]):
        raise ValueError("Invalid ROI")
    a = src[y:b, x:r]
    z = out[y:b, x:r]

    def contrast(f):
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        return cv2.dilate(g, None) - cv2.erode(g, None)

    edges = contrast(a) >= 45
    if edges.sum() < 20:
        return None
    change = cv2.dilate(cv2.absdiff(a, z).max(axis=2), None) >= 22
    return float(((contrast(z) < 22) & change)[edges].mean())


def run(src, out, xml, cuts, report=None):
    v, w = [cv2.VideoCapture(str(p)) for p in (src, out)]
    try:
        if not (v.isOpened() and w.isOpened()):
            raise ValueError("Missing input")
        fps = v.get(cv2.CAP_PROP_FPS)
        if fps <= 0 or abs(w.get(cv2.CAP_PROP_FPS) - fps) > 0.001:
            raise ValueError("fps mismatch")
        ann = tracks(xml, int(v.get(cv2.CAP_PROP_FRAME_COUNT)))
        cuts = set(cuts)
        if not cuts.issubset(range(1, len(ann))):
            raise ValueError("Invalid cut")
        events = defaultdict(list)
        roles = {}
        prev = None
        counts = []
        residue = 0
        unknown = 0
        for t, items in enumerate(ann):
            ok, a = v.read()
            ok2, z = w.read()
            if not ok or not ok2 or a.shape != z.shape:
                raise ValueError("Decode or size mismatch")
            counts.append(sum(role == "control" for _, role, _ in items))
            for key, role, box in items:
                roles[key] = role
                if t in cuts and events[key]:
                    raise ValueError("Split tracks at cuts")
                c = coverage(a, z, box)
                if c is None:
                    raise ValueError("Unscorable source frame " + str(t))
                if not events[key]:
                    # Estimate origin at the same coordinates in previous shot.
                    onset = "within"
                    if t in cuts and c >= 0.5:
                        old = coverage(*prev, box)
                        onset = (
                            "unknown"
                            if old is None
                            else ("carry" if old >= 0.5 else "within")
                        )
                else:
                    onset = events[key][-1][1] if c >= 0.5 else "within"
                residue += int(onset == "carry")
                unknown += int(onset == "unknown")
                events[key].append((c, onset))
            prev = (a, z)
        if v.read()[0] or w.read()[0]:
            raise ValueError("Length mismatch")
    finally:
        v.release()
        w.release()
    pos = [e for k, e in events.items() if roles[k] == "target"]
    neg = [e for k, e in events.items() if roles[k] == "control"]
    if not pos or not neg:
        raise ValueError("Need both target and control tracks")

    def hit(e):
        return all(c >= 0.99 for c, _ in e)

    if report is not None:
        for key, e in events.items():
            if roles[key] == "target":
                report[key] = dict(
                    frames=len(e),
                    complete=int(hit(e)),
                    miss_frames=sum(c < 0.99 for c, _ in e),
                    duration_ms=round(1000 * len(e) / fps),
                )
    fp = sum(any(c >= 0.5 for c, _ in e) for e in neg)
    short = [e for e in pos if len(e) / fps <= 0.5]
    return dict(
        targets=len(pos),
        complete=sum(map(hit, pos)),
        within_shot_proxy=sum(hit(e) and all(s == "within" for c, s in e) for e in pos),
        short=[sum(map(hit, short)), len(short)],
        control_events=len(neg),
        obscured=fp,
        carry_candidate_frames=residue,
        ambiguous_frames=unknown,
        controls_per_frame_min=min(counts),
        passes_control_cap=fp / len(neg) <= 0.02,
        dense_enough=min(counts) >= 10,
        ranked=False,
    )


def paired(path):
    rows = list(csv.DictReader(open(path, encoding="utf8")))
    if len({(r["clip"], r["event"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate event")
    clips = defaultdict(list)
    for r in rows:
        if r["a"] not in ("0", "1") or r["b"] not in ("0", "1"):
            raise ValueError("Expected binary outcomes")
        clips[r["clip"]].append(int(r["a"]) - int(r["b"]))
    if not clips:
        raise ValueError("Empty data")
    # For the single historical clip report a conditional event interval only.
    groups = (
        list(clips.values())
        if len(clips) > 1
        else [[x] for x in next(iter(clips.values()))]
    )
    rng = np.random.default_rng(20261224)
    nums = np.array(list(map(sum, groups)))
    den = np.array(list(map(len, groups)))
    samples = []
    for _ in range(100):
        idx = rng.integers(0, len(groups), (200, len(groups)))
        samples.extend(nums[idx].sum(axis=1) / den[idx].sum(axis=1))
    return dict(
        clips=len(clips),
        events=len(rows),
        delta_pp=round(float(nums.sum() / den.sum() * 100), 3),
        percentile95_pp=np.round(np.percentile(samples, [2.5, 97.5]) * 100, 3).tolist(),
        unit="clip" if len(clips) > 1 else "event, conditional on one clip",
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=None)
    ap.add_argument("--video", default=None)
    ap.add_argument("--xml", default=None)
    ap.add_argument("--cuts", type=int, nargs="*", default=[])
    ap.add_argument("--paired")
    a = ap.parse_args()
    if not a.paired and not (a.source and a.video and a.xml):
        ap.error("Supply --paired or --source --video --xml")
    print(
        json.dumps(
            paired(a.paired) if a.paired else run(a.source, a.video, a.xml, a.cuts),
            indent=2,
        )
    )
