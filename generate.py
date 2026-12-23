# SPDX-License-Identifier: Apache-2.0
"""Build public development fixtures only. Windows, FFmpeg and Pillow."""
import os, hashlib, json, subprocess, tempfile, sys
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageChops
from functools import lru_cache

W, H, N = 1280, 720, 120
ROOT = Path(__file__).resolve().parent
titles = ["客户资料", "终端配置", "消息通知", "工单详情", "寄送清单", "云端配置"]
# All strings are fixture literals. No account lookups or production input.
pages = [
    [
        ("联系人", "示例甲"),
        ("微信号", "demo-invalid!"),
        ("QQ 号", "000000000"),
        ("邮箱", "test@example.org"),
    ],
    [
        ("TOKEN=", "DEMO_Only_01lI0O"),
        ("KEY=", "SAMPLE_xyz_123"),
        ("SECRET=", "NOT_A_REAL_KEY"),
        ("MAIL=", "dev@example.org"),
    ],
    [
        ("通讯录", "示例乙"),
        ("收件人", "占位丙"),
        ("邮箱", "lab@example.org"),
        ("账号", "invalid!000"),
    ],
    [
        ("联系人", "测试甲"),
        ("客户邮箱", "ticket@example.org"),
        ("微信号", "id-invalid!"),
        ("QQ 号", "000000000"),
    ],
    [
        ("收件人", "虚构丁"),
        ("收件地址", "虚构市测试路零号"),
        ("联系邮箱", "ship@example.org"),
        ("证件号码", "000000000000000001"),
    ],
    [
        ("AccessKeyId", "LTAI_DEMO_01lI"),
        ("API_KEY", "AKID_TEST_O0O"),
        ("token:", "SAMPLE_ONLY_001"),
        ("SecretKey", "DEMO_INVALID_000"),
    ],
]
ordinary = [
    ("订单号", "ORD-2048"),
    ("版本", "v1.6.0"),
    ("状态", "等待复核"),
    ("渠道", "开发环境"),
    ("任务数", "000018"),
    ("分组", "示例分组"),
]


@lru_cache(None)
def font(size, bold=False, mono=False):
    fn = "consola.ttf" if mono else ("msyhbd.ttc" if bold else "msyh.ttc")
    return ImageFont.truetype("C:/Windows/Fonts/" + fn, size)


def render(d, t):
    dark = d in (2, 6)
    bg, panel, ink, dim, accent = (
        ("#0c1323", "#152137", "#f3f6ff", "#a7bed9", "#63e5be")
        if dark
        else ("#eef3f9", "#ffffff", "#142947", "#495e79", "#00795c")
    )
    im = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(im)
    marks = {}

    def text(x, y, value, size, fill, tag=None, mono=False, bold=False):
        f = font(size, bold, mono)
        draw.text((x, y), value, font=f, fill=fill, anchor="lt")
        if tag:
            a, b, c, e = draw.textbbox((x, y), value, font=f, anchor="lt")
            marks[tag] = (a - 2, b - 2, c + 2, e + 2)

    text(58, 38, "遮一帧    /    开发集", 22, accent, bold=True)
    text(983, 40, "D0%d    ·    SYNTHETIC" % d, 20, dim, mono=True)
    for x, r in [(48, 803), (828, 1232)]:
        draw.rounded_rectangle((x, 94, r, 646), 19, panel)
    cut = d == 4 and t >= 60
    text(88, 136, "工单归档" if cut else titles[d - 1], 34, ink, bold=True)
    text(867, 143, "运行信息", 25, ink, bold=True)
    for i, (k, v) in enumerate(ordinary):
        y = 221 + i * 65
        text(864, y, k, 20, dim, "control:k%d" % i)
        text(1000, y, v, 20, ink, "control:v%d" % i)
    for i, (k, v) in enumerate(pages[d - 1]):
        y = 224 + i * 90
        if d == 5:
            y += int(27 * min(t, 80) / 80)
        if cut:
            k, v = [
                ("工单编号", "TASK-12345"),
                ("普通文本", "审核中"),
                ("发布版本", "release_009"),
                ("项目编号", "00001888"),
            ][i]
        mono = d in (2, 6)
        text(88, y, k, 24, dim, "control:label%d" % i, mono)
        if d == 2:
            length = (t - 6 - i * 17) // 3 + 1
            if length <= 0:
                continue
            v = v[:length]
        text(
            340,
            y,
            v,
            26 if d != 5 else 19,
            ink,
            ("control:" if cut else "target:") + "row%d" % i,
            mono,
        )
    if d == 3:
        for i, (start, n) in enumerate([(9, 3), (37, 6), (76, 15)]):
            if start <= t < start + n:
                draw.rounded_rectangle((75, 568, 766, 635), 9, "#dcf8ee")
                text(96, 589, "新通知", 21, accent)
                text(280, 588, "alert%d@example.org" % i, 23, ink, "target:flash%d" % i)
    draw.rectangle((48, 683, 1232, 686), dim)
    draw.rectangle((48, 683, 48 + 1184 * t // 119, 686), accent)
    return im, marks


def write_xml(events, path):
    root = ET.Element("annotations")
    ET.SubElement(root, "version").text = "1.1"
    for j, ((shot, name), entries) in enumerate(events.items()):
        tr = ET.SubElement(
            root, "track", id=str(j), label=name.split(":")[0], source="auto"
        )
        for n, box in entries + [(entries[-1][0] + 1, entries[-1][1])]:
            if n == N:
                continue
            x, y, r, b = box
            ET.SubElement(
                tr,
                "box",
                frame=str(n),
                outside=str(int(n > entries[-1][0])),
                keyframe="1",
                occluded="0",
                xtl=str(x),
                ytl=str(y),
                xbr=str(r),
                ybr=str(b),
            )
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(d, folder):
    code = "D%02d" % d
    cuts = [60] if d == 4 else []
    events = {}
    video = folder / (code + ".mp4")
    xml = folder / (code + ".xml")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for t in range(N):
            im, marks = render(d, t)
            for key, box in marks.items():
                events.setdefault((int(bool(cuts) and t >= 60), key), []).append(
                    (t, box)
                )
            im.save(tmp / ("%03d.png" % t))
        if d == 4:
            # Capture only our own Tk client. Fail closed on any changed pixel.
            proc = subprocess.Popen(
                [
                    os.environ.get("TK_PYTHON", sys.executable),
                    str(ROOT / "window.py"),
                    str(tmp),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            )
            try:
                for t in range(N):
                    hwnd = int(proc.stdout.readline())
                    if not hwnd:
                        raise ValueError("Invalid window")
                    grab = ImageGrab.grab(window=hwnd).convert("RGB")
                    path = tmp / ("%03d.png" % t)
                    with Image.open(path) as expected:
                        if (
                            grab.size != expected.size
                            or ImageChops.difference(grab, expected).getbbox()
                        ):
                            raise ValueError(
                                (
                                    t,
                                    grab.size,
                                    grab.getpixel((0, 0)),
                                    expected.getpixel((0, 0)),
                                    ImageChops.difference(grab, expected).getbbox(),
                                )
                            )
                    grab.save(path)
                    proc.stdin.write("ok\n")
                    proc.stdin.flush()
            finally:
                proc.stdin.close()
                proc.wait(timeout=10)
        args = ["ffmpeg", "-loglevel", "error", "-y"]
        codec = ["-an", "-map_metadata", "-1", "-pix_fmt", "yuv420p", "-c:v", "libx264"]
        first = video if d != 5 else tmp / "first.mp4"
        subprocess.run(
            args
            + ["-framerate", "30", "-i", str(tmp / "%03d.png")]
            + codec
            + ["-crf", "17", str(first)],
            check=True,
        )
        if d == 5:
            subprocess.run(
                args
                + ["-i", str(first)]
                + codec
                + ["-b:v", "130k", "-maxrate", "180k", "-bufsize", "260k", str(video)],
                check=True,
            )
    write_xml(events, xml)
    return dict(
        id=code,
        title=titles[d - 1],
        cuts=cuts,
        frames=N,
        fps=30,
        sha256=digest(video),
        xml_sha256=digest(xml),
    )


if __name__ == "__main__":
    # Rebuild outside the published dataset and compare before replacing it.
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for d in [1, 2, 3, 5, 6, 4]:
        print(d, flush=True)
        rows.append(build(d, folder))
    (folder / "manifest.json").write_text(
        json.dumps(sorted(rows, key=lambda r: r["id"]), ensure_ascii=False, indent=2),
        encoding="utf8",
    )
