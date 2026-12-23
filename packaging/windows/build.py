# SPDX-License-Identifier: Apache-2.0
"""Package a reviewed standalone runtime, never the repository itself."""
import argparse
import subprocess
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--makensis", default="makensis")
    args = parser.parse_args()
    stage = args.stage.resolve()
    output = args.output.resolve()
    if (
        output.exists()
        or output.is_relative_to(stage)
        or output.suffix.lower() != ".exe"
    ):
        parser.error("Choose a new .exe outside the staging directory")
    for name in (
        "pythonw.exe",
        "Zheyizhen.exe",
        "studio.py",
        "detector.py",
        "pipeline.py",
        "media.py",
        "temporal.py",
        "editor.py",
        "review.py",
        "finish.py",
        "redact.py",
        "ffmpeg.exe",
        "ffprobe.exe",
        "app.ico",
        "python312._pth",
    ):
        if not (stage / name).is_file():
            parser.error(f"Missing {name}")
    lines = []
    for p in sorted(stage.rglob("*"), reverse=True):
        rel = p.relative_to(stage)
        if "__pycache__" in rel.parts or p.suffix.lower() == ".whl":
            continue
        if (
            p.is_symlink()
            or p.is_junction()
            or "$" in str(rel)
            or p.suffix.lower()
            in (".mp4", ".log", ".bak", ".env", ".key", ".pfx", ".p12", ".pem")
            or p.name.startswith(".env")
        ):
            parser.error(f"Unexpected {rel}")
        command = "RMDir" if p.is_dir() else "Delete"
        lines.append(f'{command} "$INSTDIR\\{rel}"')
    with tempfile.TemporaryDirectory() as d:
        manifest = Path(d) / "files.nsh"
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
        subprocess.run(
            [
                args.makensis,
                "/V2",
                "/INPUTCHARSET",
                "UTF8",
                f"/DSTAGE={stage}",
                f"/DOUTPUT={output}",
                f"/DMANIFEST={manifest}",
                str(Path(__file__).resolve().with_name("setup.nsi")),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
