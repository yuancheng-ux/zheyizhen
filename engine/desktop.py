# SPDX-License-Identifier: Apache-2.0
"""Minimal desktop file picker for the local redaction CLI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from queue import Queue


def main():
    window = tk.Tk()
    window.title("遮一帧   ·   本地录屏打码")
    window.resizable(False, False)
    window.configure(bg="#f2f6f5")

    def label(value, size=11, bold=False, color="#375368"):
        widget = tk.Label(
            window,
            text=value,
            bg="#f2f6f5",
            fg=color,
            font=("Microsoft YaHei UI", size, "bold" if bold else "normal"),
            wraplength=500,
            justify="left",
            anchor="w",
        )
        widget.pack(fill="x", padx=26, pady=5)
        return widget

    label("遮一帧    /    v0.1", 20, True, "#0b735e").pack_configure(pady=(22, 6))
    label("中文录屏自动打码", 14, True, "#172e3b")
    label("选择 5 分钟以内的 H.264 MP4。仅在本机处理。\n输出为静音副本，不覆盖原片。")
    label("自动识别可能漏遮，分享前请检查整段成片。", 10, False, "#975320")
    status = label("等待选择文件", 10)
    progress = ttk.Progressbar(window, mode="indeterminate", length=470)
    progress.pack(padx=26, pady=10, fill="x")
    result = Queue()
    busy = False

    def worker(src, dst):
        try:
            cmd = [
                os.getenv("ZYY_RUNTIME") or sys.executable,
                "-X",
                "utf8",
                str(Path(__file__).with_name("redact.py")),
                str(src),
                "-o",
                str(dst),
            ]
            p = subprocess.run(
                cmd,
                capture_output=True,
                encoding="utf8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if p.returncode:
                raise RuntimeError(
                    p.stderr.strip().splitlines()[-1][:240]
                    if p.stderr
                    else "请检查 FFmpeg 和 Python 依赖"
                )
            result.put((dst, json.loads(p.stdout.strip().splitlines()[-1]), None))
        except Exception as e:
            result.put((dst, None, str(e)))

    def poll():
        nonlocal busy
        if result.empty():
            window.after(300, poll)
            return
        dst, info, error = result.get()
        busy = False
        progress.stop()
        button.configure(state="normal", text="选择下一段录屏")
        if error:
            status.configure(text="处理失败，未替换原片")
            messagebox.showerror("处理失败", error)
        else:
            text = f"共 {info['frames']} 帧，{info['masked_frames']} 帧应用了遮罩。"
            if not info["masked_frames"]:
                text += "没有检出候选区域，请人工检查。"
            status.configure(text=text + "\n已保存到 " + str(dst))
            messagebox.showinfo("静音副本已保存", text + "\n请打开成片复核后再分享。")

    def choose():
        nonlocal busy
        name = filedialog.askopenfilename(
            title="选择本地录屏", filetypes=[("MP4", "*.mp4")]
        )
        if not name:
            return
        src = Path(name)
        dest = filedialog.asksaveasfilename(
            title="另存静音副本",
            initialdir=src.parent,
            initialfile=src.stem + ".masked.mp4",
            defaultextension=".mp4",
            filetypes=[("MP4", "*.mp4")],
        )
        if not dest:
            return
        if Path(dest).exists():
            messagebox.showwarning("文件已存在", "请使用一个新的文件名。")
            return
        busy = True
        button.configure(state="disabled", text="正在处理…")
        status.configure(text="正在识别和导出 " + src.name + "，动态画面可能耗时较长。")
        progress.start(20)
        threading.Thread(target=worker, args=(src, Path(dest)), daemon=True).start()
        window.after(300, poll)

    button = tk.Button(
        window,
        text="选择录屏并另存",
        command=choose,
        bg="#096b57",
        fg="white",
        relief="flat",
        font=("Microsoft YaHei UI", 12, "bold"),
        pady=10,
    )
    button.pack(padx=26, pady=(6, 24), fill="x")

    def close():
        if busy:
            messagebox.showinfo("仍在处理", "请等待处理完成后关闭。")
        else:
            window.destroy()

    window.protocol("WM_DELETE_WINDOW", close)
    window.mainloop()


if __name__ == "__main__":
    main()
