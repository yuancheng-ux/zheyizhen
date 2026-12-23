# SPDX-License-Identifier: Apache-2.0
"""Visual components for the desktop editor."""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageDraw
import finish

BG = "#edf0f6"
CARD = "#ffffff"
SUB = "#eff1f8"
INK = "#181d36"
MUTED = "#656f8c"
MINT = "#5845de"
GOLD = "#b05816"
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


def tile(w, h, r, color):
    im = Image.new("RGBA", (w * 2, h * 2))
    ImageDraw.Draw(im).rounded_rectangle(
        (0, 0, w * 2 - 1, h * 2 - 1), radius=r * 2, fill=color
    )
    return ImageTk.PhotoImage(im.resize((w, h), Image.Resampling.LANCZOS))


class Action(tk.Canvas):
    def __init__(self, parent, text, command, primary=False, width=None, height=35):
        width = width or max(36, 26 + sum(15 if ord(c) > 127 else 8 for c in text))
        super().__init__(
            parent,
            bg=parent["bg"],
            bd=0,
            highlightthickness=0,
            width=width,
            height=height,
            cursor="hand2",
        )
        self.command, self.title, self.primary = command, text, primary
        self.hover = self.disabled = False
        self.shapes = {}
        self.bind("<Configure>", lambda e: self.paint())
        self.bind("<Enter>", lambda e: self.enter(True))
        self.bind("<Leave>", lambda e: self.enter(False))
        self.bind("<ButtonRelease-1>", self.click)

    def click(self, e):
        if (
            not self.disabled
            and 0 <= e.x < self.winfo_width()
            and 0 <= e.y < self.winfo_height()
        ):
            self.command()

    def enter(self, value):
        self.hover = value
        self.paint()

    def configure(self, **kw):
        self.title = kw.pop("text", self.title)
        self.disabled = (
            kw.pop("state", None) == "disabled" if "state" in kw else self.disabled
        )
        super().configure(cursor="arrow" if self.disabled else "hand2", **kw)
        self.paint()

    def paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 3:
            return
        dark = self["bg"] == "#191c2c"
        color = (
            ("#4932c6" if self.hover else MINT)
            if self.primary
            else (
                ("#3b4158" if self.hover else "#292f45")
                if dark
                else ("#e1e3fc" if self.hover else SUB)
            )
        )
        fg = "white" if self.primary or dark else INK
        if self.disabled:
            color, fg = ("#24293b", "#838aa5") if dark else ("#f2f4f9", "#939bb2")
        key = w, h, color
        if len(self.shapes) > 12:
            self.shapes.clear()
        if key not in self.shapes:
            self.shapes[key] = tile(w, h, 9, color)
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=self.shapes[key])
        self.create_text(
            w / 2,
            h / 2,
            text=self.title,
            font=(FONT, 11 if h > 40 else 10, "bold" if self.primary else "normal"),
            fill=fg,
        )


button = Action


class Swatches(tk.Canvas):
    def __init__(self, parent, variable, command):
        super().__init__(parent, height=64, highlightthickness=0, bg=CARD)
        self.var, self.command = variable, command
        self.bind("<Configure>", self.paint)
        self.bind("<Button-1>", self.pick)
        variable.trace_add("write", self.paint)
        self.configure(cursor="hand2")

    def pick(self, e):
        if self["state"] == "disabled":
            return
        i = min(4, max(0, int(e.x * 5 / self.winfo_width())))
        self.var.set(tuple(finish.STYLES)[i])
        self.command(e)

    def paint(self, *args):
        self.delete("all")
        step = self.winfo_width() / 5
        self.images = []
        for i, (name, colors) in enumerate(finish.STYLES.items()):
            x = (i + 0.5) * step
            chosen = name == self.var.get()
            if chosen:
                self.images.append(tile(50, 62, 10, "#eeebff"))
                self.create_image(x, 31, image=self.images[-1])
            if i == 0:
                for a in range(5):
                    for b in range(3):
                        l = x - 17 + a * 7
                        y = 9 + b * 8
                        self.create_rectangle(
                            l,
                            y,
                            l + 7,
                            y + 8,
                            width=0,
                            fill=("#b5c0d6", "#8296b5", "#d5deeb", "#687c9c")[
                                (a * a + b * 3 + a * b) % 4
                            ],
                        )
            else:
                color = (
                    ("#%02x%02x%02x" % tuple(reversed(colors[1])))
                    if colors
                    else "#191925"
                )
                self.images.append(tile(35, 24, 6, color))
                self.create_image(x, 21, image=self.images[-1])
            self.create_text(
                x,
                47,
                text=name,
                fill=MINT if chosen else MUTED,
                font=(FONT, 9, "bold" if chosen else "normal"),
            )


class Rows(ttk.Treeview):
    def __init__(self, parent):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Tracks.Treeview",
            rowheight=34,
            background=CARD,
            fieldbackground=CARD,
            borderwidth=0,
            font=(FONT, 10),
        )
        style.layout("Tracks.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.map(
            "Tracks.Treeview",
            background=[("selected", "#eeebff")],
            foreground=[("selected", MINT)],
        )
        style.configure(
            "Vertical.TScrollbar",
            arrowsize=10,
            background="#d8dceb",
            troughcolor=CARD,
            borderwidth=0,
        )
        super().__init__(
            parent, style="Tracks.Treeview", show="tree", selectmode="browse", height=2
        )
        self.column("#0", width=200, stretch=True)

    def update_rows(self, tracks, selected):
        self.delete(*self.get_children())
        for i, t in enumerate(tracks):
            color = (MINT if t.auto else GOLD) if t.enabled else MUTED
            self.tag_configure(color, foreground=color)
            text = f"{t.label}      {t.start+1} – {t.end+1} 帧" + (
                "" if t.enabled else "   停用"
            )
            self.insert("", "end", iid=str(i), text=text, tags=(color,))
        if selected >= 0:
            self.selection_set(str(selected))
            self.see(str(selected))


def logo(size):
    im = Image.new("RGBA", (256, 256))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 255, 255), 62, MINT)
    for x in [52, 204]:
        for y in [60, 196]:
            d.line(
                [
                    (x + (41 if x < 128 else -41), y),
                    (x, y),
                    (x, y + (36 if y < 128 else -36)),
                ],
                "white",
                15,
            )
    for i in range(4):
        for j in range(2):
            x = 76 + i * 26
            y = 102 + j * 26
            d.rectangle(
                (x, y, x + 25, y + 25),
                ("#b1a8ff", "#fafaff", "#8fead5", "#c4bfff")[(i + j * 3) % 4],
            )
    return im.resize((size, size), Image.Resampling.LANCZOS)


def welcome(root, open_file):
    panel = tk.Canvas(root, highlightthickness=0, bg="#f6f6ff")
    panel.place(relwidth=1, relheight=1)
    panel.brand = ImageTk.PhotoImage(logo(38))
    panel.cta = button(panel, "＋   打开本地录屏", open_file, True, 200, 50)

    def paint(event):
        w, h = event.width, event.height
        panel.delete("all")
        x = int(w * 0.095)
        y = h // 2
        panel.create_image(x, 48, image=panel.brand, anchor="w")

        def text(a, b, s, c=INK, sz=11, weight="normal"):
            panel.create_text(a, b, anchor="w", text=s, font=(FONT, sz, weight), fill=c)

        text(x + 49, 48, "遮一帧", INK, 16, "bold")
        text(w - x - 153, 48, "●   本地处理    /    v0.4", MUTED, 10)
        text(x, y - 160, "录屏隐私编辑器", MINT, 12, "bold")
        text(x, y - 95, "分享录屏前，", INK, 32, "bold")
        text(x, y - 29, "先遮住隐私。", MINT, 32, "bold")
        text(x, y + 35, "扫描敏感文字，逐帧检查，再导出静音副本。", MUTED, 11)
        panel.cta.place(x=x, y=y + 88)
        text(x, y + 174, "H.264 MP4    /    最长 5 分钟    /    最高 1080p", MUTED, 9)
        panel.art = ImageTk.PhotoImage(poster(int(w * 0.42)))
        panel.create_image(w * 0.724, y + 4, image=panel.art)
        text(
            x,
            h - 40,
            "视频留在这台电脑上。自动识别可能遗漏，请在分享前复核。",
            MUTED,
            9,
        )

    panel.bind("<Configure>", paint)
    return panel


def poster(size):
    im = Image.new("RGBA", (1000, 1000))
    d = ImageDraw.Draw(im)
    d.ellipse((58, 58, 942, 942), fill="#e9e6ff")
    for i in range(12):
        for j in range(12):
            x, y = 100 + i * 73, 102 + j * 73
            d.ellipse((x, y, x + 6, y + 6), fill="#c0bbec")

    def sheet(x, y, w, h, r, c):
        d.rounded_rectangle((x, y, x + w, y + h), radius=r, fill=c)

    sheet(204, 176, 664, 550, 56, "#b9b1ff")
    sheet(119, 236, 720, 545, 52, "#342e72")
    sheet(119, 220, 720, 545, 52, MINT)
    sheet(148, 250, 662, 395, 30, "#fbfbff")
    d.ellipse((197, 303, 306, 412), fill="#d9d5ff")
    d.ellipse((232, 322, 272, 362), fill="#9184f5")
    d.pieslice((215, 365, 289, 421), 180, 360, fill="#9184f5")
    for x, y, w in [(344, 316, 286), (344, 368, 188), (198, 475, 470), (198, 533, 390)]:
        sheet(x, y, w, 23, 11, "#d9d9ee")
    d.polygon([(184, 681), (184, 728), (224, 704)], fill="white")
    sheet(265, 699, 484, 10, 5, "#988ef4")
    sheet(265, 699, 206, 10, 5, "#ffffff")
    d.ellipse((451, 685, 489, 723), fill="white")
    sheet(345, 421, 556, 200, 34, "#201954")
    for i in range(10):
        for j in range(3):
            x = 373 + i * 50
            y = 446 + j * 50
            d.rectangle(
                (x, y, x + 49, y + 49),
                fill=("#7de0cb", "#afa5ff", "#edf0ff", "#7161e8", "#4ab9b3")[
                    (i * 7 + j * 3 + i * j * j) % 5
                ],
            )
    for x, y, r in [(837, 155, 48), (143, 805, 30), (918, 676, 24)]:
        d.polygon(
            [
                (x - r, y),
                (x - r * 0.22, y - r * 0.22),
                (x, y - r),
                (x + r * 0.22, y - r * 0.22),
                (x + r, y),
                (x + r * 0.22, y + r * 0.22),
                (x, y + r),
                (x - r * 0.22, y + r * 0.22),
            ],
            fill="#27b89d",
        )
    return im.resize((size, size), Image.Resampling.LANCZOS)
