# SPDX-License-Identifier: Apache-2.0
"""Score a directory of six frame-aligned outputs without inspecting audit logs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse, hashlib, json, tempfile
import cv2
import bench

DEV = Path(__file__).resolve().parent / "dev"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(folder):
    items = json.loads((DEV / "manifest.json").read_text(encoding="utf8"))
    if [r["id"] for r in items] != [f"D{i:02}" for i in range(1, 7)]:
        raise ValueError("Incomplete manifest")
    clips = {}
    events = []
    for row in items:
        key = row["id"]
        src = DEV / (key + ".mp4")
        xml = DEV / (key + ".xml")
        if sha(src) != row["sha256"] or sha(xml) != row["xml_sha256"]:
            raise ValueError("Source or annotations changed: " + key)
        details = {}
        clips[key] = bench.run(src, folder / src.name, xml, row["cuts"], details)
        events.extend(dict(clip=key, event=k, **v) for k, v in details.items())

    def total(k):
        return sum(c[k] for c in clips.values())

    def bucket(ms):
        group = [r for r in events if r["duration_ms"] == ms]
        return [sum(r["complete"] for r in group), len(group)]

    return dict(
        complete=total("complete"),
        targets=len(events),
        control_events=total("control_events"),
        obscured=total("obscured"),
        passes_control_cap=total("obscured") / total("control_events") <= 0.02,
        dense=all(r["dense_enough"] for r in clips.values()),
        ranked=False,
        flash_ms={str(ms): bucket(ms) for ms in [100, 200, 500]},
        clips=clips,
        events=events,
    )


def self_test():
    # These controls are generated locally for scoring tests, never for ranking.
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for mode in ["unchanged", "black", "boxes"]:
            if mode != "unchanged":
                for src in sorted(DEV.glob("D*.mp4")):
                    cap = cv2.VideoCapture(str(src))
                    w = cv2.VideoWriter(
                        str(work / src.name),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        30,
                        (1280, 720),
                    )
                    if not w.isOpened():
                        raise RuntimeError("mp4v unavailable")
                    for items in bench.tracks(src.with_suffix(".xml"), 120):
                        ok, a = cap.read()
                        if not ok:
                            raise ValueError(src)
                        if mode == "black":
                            a[:] = 0
                        else:
                            for _, role, (x, y, r, b) in items:
                                if role == "target":
                                    a[y - 4 : b + 4, x - 4 : r + 4] = 0
                        w.write(a)
                    w.release()
                    cap.release()
            result = evaluate(DEV if mode == "unchanged" else work)
            print(
                mode,
                {k: v for k, v in result.items() if k not in ("events", "clips")},
                flush=True,
            )
            if not result["dense"] or result["targets"] != 27:
                raise AssertionError("Dataset structure")
            if mode == "unchanged" and (result["complete"] or result["obscured"]):
                raise AssertionError(mode)
            if mode == "black" and result["passes_control_cap"]:
                raise AssertionError(mode)
            if mode == "boxes" and (result["complete"] != 27 or result["obscured"]):
                raise AssertionError(mode)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path, nargs="?")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
    elif args.folder:
        print(json.dumps(evaluate(args.folder), indent=2))
    else:
        ap.error("Pass output directory or --self-test")
