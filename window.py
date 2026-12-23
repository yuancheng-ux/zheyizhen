# SPDX-License-Identifier: Apache-2.0
"""Local fixture-only Tk window for generate.py. No desktop capture."""
import tkinter as tk, sys, ctypes
from pathlib import Path

ctypes.windll.user32.SetProcessDPIAware()
w = tk.Tk()
w.overrideredirect(True)
w.geometry("1280x720+10+10")
label = tk.Label(w, borderwidth=0, highlightthickness=0, padx=0, pady=0)
label.pack()
try:
    for t in range(120):
        image = tk.PhotoImage(file=str(Path(sys.argv[1]) / ("%03d.png" % t)))
        label.configure(image=image)
        w.lower()
        w.update()
        print(int(w.wm_frame(), 16), flush=True)
        if not sys.stdin.readline():
            break
finally:
    w.destroy()
