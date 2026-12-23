# SPDX-License-Identifier: Apache-2.0
"""Zheyizhen 0.3.1: local frame editor."""
import ctypes
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if (BASE / "python312._pth").exists():
    os.environ["PATH"] = str(BASE) + os.pathsep + os.environ["PATH"]
    os.environ["TCL_LIBRARY"] = str(BASE / "tcl" / "tcl8.6")
    os.environ["TK_LIBRARY"] = str(BASE / "tcl" / "tk8.6")
sys.path.insert(0, str(BASE))
from dataclasses import replace
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import queue
import time
import cv2
from PIL import Image, ImageTk
from review import Track, scan, export, stamp, apply_masks, Cancelled
import redact
import finish

BG = "#0d131c"
CARD = "#17212e"
SUB = "#223246"
INK = "#f2f6fa"
MUTED = "#aec0d2"
MINT = "#61e3bf"
GOLD = "#ffc476"
FONT = "Microsoft YaHei UI"


def frame(parent, color=CARD, **kw):
    return tk.Frame(parent, bg=color, **kw)


def label(parent, text, size=10, fg=INK, bold=False, **kw):
    return tk.Label(
        parent,
        text=text,
        fg=fg,
        bg=parent["bg"],
        font=(FONT, size, "bold" if bold else "normal"),
        **kw,
    )


def button(parent, text, fn, primary=False):
    return tk.Button(
        parent,
        text=text,
        command=fn,
        font=(FONT, 10, "bold" if primary else "normal"),
        padx=11,
        pady=6,
        relief="flat",
        bd=0,
        cursor="hand2",
        bg=MINT if primary else SUB,
        fg=BG if primary else INK,
        activebackground="#91f5d6",
        activeforeground=BG,
        disabledforeground="#758ba2",
        takefocus=False,
    )


def clock(frame, fps):
    t = int(frame * 1000 / fps)
    return f"{t//60000:02}:{t//1000%60:02}.{t%1000:03}"


def rect(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))


class Editor:
    def __init__(self, root):
        self.root = root
        root.title("遮一帧   /   录屏隐私编辑器")
        root.configure(bg=BG)
        root.geometry(
            f"{min(1280,root.winfo_screenwidth()-60)}x{min(820,root.winfo_screenheight()-95)}"
        )
        root.minsize(920, 610)
        if os.name == "nt" and (BASE / "app.ico").exists():
            root.iconbitmap(str(BASE / "app.ico"))
        self.src = self.cap = self.img = None
        self.idx = self.serial = 0
        self.tracks = []
        self.selected = -1
        self.undo_stack = []
        self.redo_stack = []
        self.busy = self.dirty = self.playing = self.reveal = False
        self.drag = self.next_tick = None
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.job = ""
        self.transform = None
        self.mode = "draw"
        self.build()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<KeyPress>", self.key)
        root.bind("<ButtonRelease-1>", self.hide_original, add="+")
        root.bind("<FocusOut>", self.hide_original, add="+")
        self.controls()
        self.paint()

    def build(self):
        header = frame(self.root, BG)
        header.pack(fill="x", padx=18, pady=12)
        label(header, "◩  遮一帧", 16, MINT, True).pack(side="left")
        label(header, " v0.3", 9, MUTED).pack(side="left", padx=(0, 14))
        self.save_btn = button(header, "导出静音副本  ↗", self.save, True)
        self.save_btn.pack(side="right")
        self.scan_btn = button(header, "自动扫描", self.analyze)
        self.scan_btn.pack(side="right", padx=9)
        self.load_btn = button(header, "打开录屏", self.open_dialog)
        self.load_btn.pack(side="right")
        self.style = tk.StringVar(value=finish.DEFAULT)
        self.style_btn = ttk.Combobox(
            header,
            width=6,
            textvariable=self.style,
            values=tuple(finish.STYLES),
            state="readonly",
            font=(FONT, 10),
        )
        self.style_btn.pack(side="right", padx=(4, 12), ipady=3)
        self.style_btn.bind("<<ComboboxSelected>>", self.restyle)
        label(header, "遮罩", 10, MUTED).pack(side="right")
        self.title = label(header, "尚未打开文件", 10, MUTED)
        self.title.pack(side="left", padx=5)
        bottom = frame(self.root, BG)
        bottom.pack(side="bottom", fill="x", padx=18, pady=(5, 9))
        self.stop_btn = button(bottom, "取消任务", self.stop_job)
        self.status = label(
            bottom, "仅本地处理   ·   自动打码可能漏遮，分享前请复核成片", 9, MUTED
        )
        self.status.pack(side="left")
        self.progress = ttk.Progressbar(bottom, length=170, maximum=100)
        self.line = tk.Canvas(
            self.root, bg=CARD, height=112, bd=0, highlightthickness=0, cursor="hand2"
        )
        self.line.pack(side="bottom", fill="x", padx=16, pady=(8, 0))
        self.line.bind("<Configure>", lambda e: self.timeline())
        self.line.bind("<Button-1>", self.scrub)
        self.line.bind("<B1-Motion>", self.scrub)
        self.line.bind("<ButtonRelease-1>", lambda e: self.refresh_fields())
        body = frame(self.root, BG)
        body.pack(fill="both", expand=True, padx=16)
        side = frame(body, width=269)
        side.pack(side="right", fill="y", padx=(10, 0))
        side.pack_propagate(False)
        s = frame(side)
        s.pack(fill="x", padx=12, pady=(10, 5))
        self.badge = label(s, "遮罩  0", 11, INK, True)
        self.badge.pack(side="left")
        self.redo_btn = button(s, "重做", lambda: self.undo(True))
        self.redo_btn.pack(side="right")
        self.undo_btn = button(s, "撤销", self.undo)
        self.undo_btn.pack(side="right", padx=6)
        info = frame(side)
        info.pack(side="bottom", fill="x", padx=12, pady=11)
        label(info, "生效帧范围   /   含首尾两帧", 9, MUTED).pack(anchor="w")
        row = frame(info)
        row.pack(fill="x", pady=6)
        self.start = tk.StringVar()
        self.end = tk.StringVar()
        for var in [self.start, self.end]:
            entry = tk.Entry(
                row,
                textvariable=var,
                bg=BG,
                fg=INK,
                insertbackground=MINT,
                font=("Consolas", 11),
                width=7,
                relief="flat",
                justify="center",
            )
            entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
            entry.bind("<Return>", lambda e: self.apply_range())
        self.apply_btn = button(row, "应用", self.apply_range, True)
        self.apply_btn.pack(side="left")
        row = frame(info)
        row.pack(fill="x")
        self.left_btn = button(row, "当前帧为起点", lambda: self.boundary(True))
        self.right_btn = button(row, "当前帧为终点", lambda: self.boundary(False))
        self.left_btn.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.right_btn.pack(side="left", expand=True, fill="x")
        row = frame(info)
        row.pack(fill="x", pady=(7, 0))
        self.enable_btn = button(row, "停用", self.toggle)
        self.enable_btn.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.remove_btn = button(row, "删除遮罩", self.delete)
        self.remove_btn.pack(side="right", expand=True, fill="x")
        label(side, "选择一项跳转到起始帧", 9, MUTED).pack(
            anchor="w", padx=12, pady=(0, 5)
        )
        wrap = frame(side, BG)
        wrap.pack(fill="both", expand=True, padx=12)
        self.items = tk.Listbox(
            wrap,
            bg=BG,
            highlightthickness=0,
            bd=0,
            fg=INK,
            selectbackground="#294d55",
            activestyle="none",
            selectforeground="white",
            font=(FONT, 10),
            height=3,
            exportselection=False,
        )
        sb = ttk.Scrollbar(wrap, command=self.items.yview)
        sb.pack(side="right", fill="y")
        self.items.configure(yscrollcommand=sb.set)
        self.items.pack(fill="both", expand=True)
        self.items.bind("<<ListboxSelect>>", self.select)
        left = frame(body)
        left.pack(fill="both", expand=True)
        toolbar = frame(left)
        toolbar.pack(side="bottom", fill="x", padx=9, pady=9)
        self.buttons = []
        for txt, cmd in [
            ("◀", lambda: self.go(self.idx - 1)),
            ("播放", self.play),
            ("▶", lambda: self.go(self.idx + 1)),
        ]:
            b = button(toolbar, txt, cmd)
            b.pack(side="left", padx=(0, 5))
            self.buttons.append(b)
        self.time = label(toolbar, "00:00.000", 9, INK)
        self.time.pack(side="left", padx=5)
        self.original = button(toolbar, "按住看原片", lambda: None)
        self.original.pack(side="right")
        self.original.bind("<ButtonPress-1>", self.show_original)
        self.original.bind("<Leave>", self.hide_original)
        self.edit_btn = button(toolbar, "重画所选", self.rebox)
        self.edit_btn.pack(side="right", padx=6)
        self.view = tk.Canvas(
            left, bg="#070d15", highlightthickness=0, bd=0, cursor="crosshair"
        )
        self.view.pack(fill="both", expand=True)
        self.view.bind("<Configure>", lambda e: self.paint())
        self.view.bind("<Button-1>", self.begin)
        self.view.bind("<B1-Motion>", self.move)
        self.view.bind("<ButtonRelease-1>", self.finish)

    def note(self, text):
        self.status.configure(text=text)

    def restyle(self, event):
        if self.tracks:
            self.dirty = True
        self.view.focus_set()
        self.paint()
        self.note("已切换全片遮罩样式，导出将使用相同效果。")

    def controls(self):
        self.style_btn.configure(state="disabled" if self.busy else "readonly")
        ready = self.cap is not None and not self.busy
        sel = ready and 0 <= self.selected < len(self.tracks)

        def enabled(widget, allow):
            widget.configure(state="normal" if allow else "disabled")

        enabled(self.load_btn, not self.busy)
        for b in self.buttons + [self.original, self.scan_btn]:
            enabled(b, ready)
        enabled(self.save_btn, ready and any(t.enabled for t in self.tracks))
        enabled(self.undo_btn, ready and self.undo_stack)
        enabled(self.redo_btn, ready and self.redo_stack)
        for b in [
            self.left_btn,
            self.right_btn,
            self.apply_btn,
            self.remove_btn,
            self.enable_btn,
            self.edit_btn,
        ]:
            enabled(b, sel)
        self.items.configure(state="normal" if not self.busy else "disabled")
        self.enable_btn.configure(
            text="启用" if sel and not self.tracks[self.selected].enabled else "停用"
        )

    def key(self, e):
        if self.busy or self.cap is None or isinstance(e.widget, tk.Entry):
            return
        if e.keysym == "Left":
            self.go(self.idx - 1)
        elif e.keysym == "Right":
            self.go(self.idx + 1)
        elif e.keysym == "space":
            self.play()
        elif e.keysym == "Escape":
            self.drag = None
            self.mode = "draw"
            self.paint()
        elif e.state & 4 and e.keysym.lower() in ("z", "y"):
            self.undo(e.keysym.lower() == "y")
        else:
            return
        return "break"

    def discard(self):
        return not self.dirty or messagebox.askyesno(
            "尚未导出", "当前遮罩仅保存在内存中。放弃本次编辑？"
        )

    def close(self):
        if self.busy:
            self.note("请先取消当前任务，再关闭窗口。")
            return
        if self.discard():
            if self.cap:
                self.cap.release()
            self.root.destroy()

    def open_dialog(self):
        self.pause()
        path = filedialog.askopenfilename(filetypes=[("MP4 视频", "*.mp4")])
        if path and self.discard():
            try:
                self.load(Path(path))
            except Exception as exc:
                messagebox.showerror("无法打开录屏", str(exc))

    def load(self, src):
        src = Path(src).resolve()
        if src.suffix.lower() != ".mp4" or not src.is_file():
            raise ValueError("请选择本地 MP4 文件")
        meta = redact.probe(src)
        cap = cv2.VideoCapture(str(src))
        ok, img = cap.read()
        if not ok:
            cap.release()
            raise ValueError("无法解码视频")
        if self.cap:
            self.cap.release()
        self.src, self.cap, self.img, self.meta, self.version = (
            src,
            cap,
            img,
            meta,
            stamp(src),
        )
        self.w, self.h, self.fps, self.n = meta
        self.idx = self.serial = 0
        self.dirty = self.reveal = False
        self.mode = "draw"
        self.drag = None
        self.tracks = []
        self.selected = -1
        self.undo_stack.clear()
        self.redo_stack.clear()
        filename = src.name if len(src.name) <= 20 else src.name[:14] + "…mp4"
        self.title.configure(text=f"{filename}    {self.w} × {self.h}")
        self.note(
            "拖动画框补遮   ·   空格播放   ·   ← → 逐帧   ·   手动框默认持续至片尾"
        )
        self.refresh()

    def refresh(self):
        self.items.delete(0, "end")
        for k, t in enumerate(self.tracks):
            self.items.insert(
                "end",
                f"  {t.label}    {t.start+1} – {t.end+1} 帧"
                + ("" if t.enabled else "  已停用"),
            )
            self.items.itemconfigure(
                k, fg=(MINT if t.auto else GOLD) if t.enabled else MUTED
            )
        self.badge.configure(text=f"遮罩  {len(self.tracks)}")
        if self.selected >= 0:
            self.items.selection_set(self.selected)
            self.items.see(self.selected)
        self.refresh_fields()
        self.controls()
        self.paint()
        self.timeline()

    def refresh_fields(self):
        t = self.tracks[self.selected] if self.selected >= 0 else None
        self.start.set(str(t.start + 1) if t else "")
        self.end.set(str(t.end + 1) if t else "")

    def select(self, e):
        if self.busy or not self.items.curselection():
            return
        self.selected = self.items.curselection()[0]
        self.mode = "draw"
        self.go(self.tracks[self.selected].start)
        self.refresh_fields()
        self.controls()

    def change(self, tracks, selection):
        self.pause()
        self.mode = "draw"
        self.undo_stack = (self.undo_stack + [(self.tracks, self.selected)])[-30:]
        self.redo_stack.clear()
        self.tracks, self.selected = tracks, selection
        self.dirty = True
        self.refresh()

    def undo(self, redo=False):
        source, to = (
            (self.redo_stack, self.undo_stack)
            if redo
            else (self.undo_stack, self.redo_stack)
        )
        if not source:
            return
        self.pause()
        self.mode = "draw"
        to.append((self.tracks, self.selected))
        self.tracks, self.selected = source.pop()
        self.dirty = True
        self.refresh()

    def modify(self, **args):
        k = self.selected
        tracks = self.tracks.copy()
        tracks[k] = replace(tracks[k], **args)
        self.change(tracks, k)

    def apply_range(self):
        if self.busy or self.selected < 0:
            return
        try:
            a, b = int(self.start.get()) - 1, int(self.end.get()) - 1
            if not 0 <= a <= b < self.n:
                raise ValueError()
        except ValueError:
            self.note(f"请输入 1 到 {self.n} 之间的帧号，起点不能晚于终点。")
            return
        self.modify(start=a, end=b)
        self.view.focus_set()
        self.note("时间范围已更新。超出自动轨迹的部分使用最近端点的位置。")

    def boundary(self, left):
        (self.start if left else self.end).set(str(self.idx + 1))
        self.apply_range()

    def toggle(self):
        self.modify(enabled=not self.tracks[self.selected].enabled)

    def delete(self):
        k = self.selected
        self.change(self.tracks[:k] + self.tracks[k + 1 :], -1)

    def rebox(self):
        self.pause()
        self.mode = "replace"
        self.note("拖动重画所选遮罩，将在整个选定区间改用固定框。Esc 取消。")

    def show_original(self, e):
        if self.cap and not self.busy:
            self.reveal = True
            self.paint()

    def hide_original(self, e=None):
        if self.reveal:
            self.reveal = False
            self.paint()

    def project(self, x, y):
        dx, dy, s = self.transform
        return dx + s * x, dy + s * y

    def pos(self, e):
        dx, dy, s = self.transform
        return (
            min(self.w, max(0, round((e.x - dx) / s))),
            min(self.h, max(0, round((e.y - dy) / s))),
        )

    def begin(self, e):
        self.view.focus_set()
        if self.busy:
            return
        if not self.cap:
            self.open_dialog()
            return
        self.pause()
        self.drag = self.pos(e)

    def move(self, e):
        if self.drag:
            self.view.delete("drag")
            self.view.create_rectangle(
                *self.project(*self.drag),
                *self.project(*self.pos(e)),
                outline=GOLD,
                width=2,
                tags="drag",
            )

    def finish(self, e):
        if not self.drag:
            return
        self.view.delete("drag")
        box = rect(self.drag, self.pos(e))
        self.drag = None
        if box[2] - box[0] < 4 or box[3] - box[1] < 4:
            return
        self.serial += 1
        name = f"手动 {self.serial:02}"
        if self.mode == "replace" and self.selected >= 0:
            self.modify(label=name, boxes=(box,), auto=False, enabled=True)
        else:
            self.change(
                self.tracks + [Track(name, self.idx, self.n - 1, (box,))],
                len(self.tracks),
            )
        self.note("已添加固定遮罩。可在右侧调整生效帧范围。")

    def paint(self):
        v = self.view
        v.delete("all")
        w, h = v.winfo_width(), v.winfo_height()
        if self.img is None:
            v.create_rectangle(
                w / 2 - 66, h / 2 - 82, w / 2 + 66, h / 2 - 8, outline=MINT, width=2
            )
            v.create_polygon(
                w / 2 - 8,
                h / 2 - 58,
                w / 2 + 15,
                h / 2 - 45,
                w / 2 - 8,
                h / 2 - 32,
                fill=MINT,
            )
            v.create_text(
                w / 2,
                h / 2 + 29,
                text="点击打开本地录屏",
                fill=INK,
                font=(FONT, 16, "bold"),
            )
            v.create_text(
                w / 2,
                h / 2 + 67,
                text="H.264 MP4   /   5 分钟内   /   最多 1080p",
                fill=MUTED,
                font=(FONT, 10),
            )
            return
        s = min(w / self.w, h / self.h)
        a, b = max(1, round(s * self.w)), max(1, round(s * self.h))
        dx, dy = (w - a) // 2, (h - b) // 2
        self.transform = (dx, dy, s)
        img = self.img.copy()
        if not self.reveal:
            apply_masks(img, self.tracks, self.idx, self.style.get())
        rgb = cv2.cvtColor(
            cv2.resize(img, (a, b), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB
        )
        self.photo = ImageTk.PhotoImage(Image.fromarray(rgb))
        v.create_image(dx, dy, image=self.photo, anchor="nw")
        if self.reveal:
            v.create_text(
                15, 15, anchor="nw", text="原片预览", fill=GOLD, font=(FONT, 13, "bold")
            )
        elif self.selected >= 0:
            t = self.tracks[self.selected]
            for x, y, r, bot in t.at(self.idx):
                v.create_rectangle(
                    *self.project(x, y),
                    *self.project(r, bot),
                    outline=MINT if t.auto else GOLD,
                    width=2,
                )
        self.time.configure(
            text=f"{clock(self.idx,self.fps)}   {self.idx+1}/{self.n} 帧"
        )

    def timeline(self):
        c = self.line
        c.delete("all")
        left = 76
        right = max(left + 1, c.winfo_width() - 20)
        for y, txt, color in [(46, "自动", MINT), (80, "手动", GOLD)]:
            c.create_text(19, y + 9, text=txt, fill=color, font=(FONT, 10), anchor="w")
            c.create_rectangle(left, y, right, y + 18, fill=SUB, width=0)
        if not self.cap:
            return
        scale = (right - left) / self.n
        for i in range(6):
            x = left + (right - left) * i / 5
            c.create_text(
                x,
                19,
                text=clock(round((self.n - 1) * i / 5), self.fps),
                fill=MUTED,
                anchor="w" if i == 0 else "e" if i == 5 else "center",
                font=("Consolas", 10),
            )
            c.create_line(x, 32, x, 102, fill="#344659")
        for i, t in enumerate(self.tracks):
            if not t.enabled:
                continue
            y = 46 if t.auto else 80
            c.create_rectangle(
                left + t.start * scale,
                y,
                left + (t.end + 1) * scale,
                y + 18,
                width=0,
                fill="#276d68" if t.auto else "#956234",
            )
        if self.selected >= 0:
            t = self.tracks[self.selected]
            y = 46 if t.auto else 80
            c.create_rectangle(
                left + t.start * scale,
                y,
                left + (t.end + 1) * scale,
                y + 18,
                outline=MINT if t.auto else GOLD,
                width=2,
                dash=() if t.enabled else (4, 3),
            )
        x = left + (self.idx + 0.5) * scale
        c.create_polygon(x - 6, 31, x + 6, 31, x, 40, fill=INK)
        c.create_line(x, 33, x, 105, fill=INK, width=2)

    def scrub(self, e):
        if self.cap and not self.busy:
            self.go(int((e.x - 76) * self.n / max(1, self.line.winfo_width() - 96)))

    def go(self, k, play=False):
        if not self.cap or self.busy:
            return
        if not play:
            self.pause()
        k = min(self.n - 1, max(0, k))
        if self.idx != k:
            if k != self.idx + 1:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, k)
            ok, img = self.cap.read()
            if not ok:
                self.pause()
                self.note("无法定位到该帧，请检查文件。")
                return
            self.img = img
            self.idx = k
        self.paint()
        self.timeline()

    def pause(self):
        self.playing = False
        if self.next_tick:
            self.root.after_cancel(self.next_tick)
            self.next_tick = None
        self.buttons[1].configure(text="播放")

    def play(self):
        if self.playing:
            self.pause()
            return
        if self.idx == self.n - 1:
            self.go(0)
        self.playing = True
        self.buttons[1].configure(text="暂停")
        self.base = time.monotonic() - self.idx / float(self.fps)
        self.tick()

    def tick(self):
        self.next_tick = None
        if not self.playing:
            return
        self.go(round((time.monotonic() - self.base) * float(self.fps)), True)
        if self.idx >= self.n - 1:
            self.pause()
        elif self.playing:
            self.next_tick = self.root.after(max(10, int(1000 / self.fps)), self.tick)

    def analyze(self):
        self.pause()
        if any(t.auto for t in self.tracks) and not messagebox.askyesno(
            "重新扫描", "替换自动遮罩？手动遮罩将保留。"
        ):
            return
        self.launch("扫描", lambda cb: scan(self.src, self.meta, cb))

    def save(self):
        self.pause()
        d = filedialog.asksaveasfilename(
            initialdir=self.src.parent,
            initialfile=self.src.stem + ".masked.mp4",
            defaultextension=".mp4",
            filetypes=[("MP4", "*.mp4")],
            title="另存打码视频 · 不保留音轨",
        )
        if d:
            style = self.style.get()
            self.launch(
                "导出",
                lambda cb: export(self.src, d, self.meta, self.tracks, cb, style),
            )

    def stop_job(self):
        self.cancel.set()
        self.note("正在取消，等待当前帧处理完成…")

    def launch(self, job, func):
        self.pause()
        self.hide_original()
        self.busy = True
        self.job = job
        self.cancel.clear()
        self.drag = None
        self.mode = "draw"
        self.controls()
        self.stop_btn.pack(side="right")
        self.progress.pack(side="right", padx=12)
        self.progress["value"] = 0
        self.note(job + "中…")

        def progress(i, n):
            if self.cancel.is_set():
                raise Cancelled()
            if i % max(1, n // 400) == 0:
                self.events.put(("progress", (i, n)))

        def worker():
            try:
                if stamp(self.src) != self.version:
                    raise ValueError("源文件已变更，请重新打开。")
                result = func(progress)
                if job == "扫描" and stamp(self.src) != self.version:
                    raise ValueError("源文件已变更，请重新打开。")
                self.events.put(("done", result))
            except Cancelled:
                self.events.put(("cancel", None))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(70, self.poll)

    def poll(self):
        while True:
            try:
                kind, data = self.events.get_nowait()
            except queue.Empty:
                self.root.after(70, self.poll)
                return
            if kind == "progress":
                i, n = data
                self.progress["value"] = 100 * i / n
                if not self.cancel.is_set():
                    self.note(f"{self.job}中   {i}/{n} 帧   ·   {100*i/n:.0f}%")
                continue
            self.busy = False
            self.stop_btn.pack_forget()
            self.progress.pack_forget()
            self.controls()
            if kind == "cancel":
                self.note("任务已取消，保留原有编辑。")
            elif kind == "error":
                self.note("任务失败，请检查文件。")
                messagebox.showerror("处理失败", data)
            elif self.job == "扫描":
                self.change(data + [t for t in self.tracks if not t.auto], -1)
                self.note(
                    f"生成 {len(data)} 条自动轨迹   ·   逐帧检查后可拖动画框补遮。"
                    if data
                    else "未检出遮罩不代表安全。请检查画面并手动框选。"
                )
            else:
                self.dirty = False
                self.note("已导出静音副本，请在分享前复核成片。")
                messagebox.showinfo("已保存", "请复核静音成片后再分享。\n" + str(data))
            return


def main():
    if os.name == "nt":
        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.tk.call("tk", "scaling", min(1.45, float(root.tk.call("tk", "scaling"))))
    app = Editor(root)
    if len(sys.argv) > 1:
        try:
            app.load(Path(sys.argv[1]))
        except Exception as e:
            messagebox.showerror("打开失败", str(e))
    root.mainloop()


if __name__ == "__main__":
    main()
