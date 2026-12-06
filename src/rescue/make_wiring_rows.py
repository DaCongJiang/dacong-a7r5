"""A7R5 救砖接线表 · 一根线一行（彻底不重叠）。"""
from PIL import Image, ImageDraw, ImageFont

W, H = 2200, 1500
img = Image.new("RGB", (W, H), (252, 250, 247))
d = ImageDraw.Draw(img)
FONT = r"C:\Windows\Fonts\msyh.ttc"
BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def f(s, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, s)


def text(x, y, s, size=24, color=(60, 55, 65), bold=False, anchor=None):
    d.text((x, y), s, font=f(size, bold), fill=color, anchor=anchor)


# 背景
for y in range(H):
    t = y / H
    d.line([(0, y), (W, y)], fill=(int(252 - 6 * t), int(250 - 4 * t), int(247 + 2 * t)))

text(1100, 48, "A7R5 救砖接线表 · 一根线一行", 46, (70, 90, 150), True, anchor="mm")
text(1100, 100, "8 根线，每行独立，照着接就不会错  (^_^)", 24, (150, 130, 145), False, anchor="mm")

ROWS = [
    ("Multi 2", "GND", "RP2040 · GND", (70, 175, 120), "r"),
    ("Multi 7", "UART RX", "RP2040 · GP28", (235, 90, 105), "r"),
    ("Multi 8", "UART TX", "RP2040 · GP29", (240, 155, 60), "r"),
    ("Multi 9", "RESET", "RP2040 · GP27", (165, 105, 220), "r"),
    ("Multi A1", "VBUS", "USB-C · 5V", (235, 90, 105), "u"),
    ("Multi A2", "D-", "USB-C · D-", (140, 140, 160), "u"),
    ("Multi A3", "D+", "USB-C · D+", (70, 175, 120), "u"),
    ("Multi A5", "GND", "USB-C · GND", (70, 175, 120), "u"),
]

# 分组标题
text(360, 150, "相机侧 · Multi 15pin 公头", 26, (40, 110, 70), True, anchor="mm")
text(1820, 150, "目标端", 26, (60, 80, 140), True, anchor="mm")

y0 = 210
step = 140
for i, (left, sig, right, color, kind) in enumerate(ROWS):
    y = y0 + i * step
    cy = y + 50
    # 交替行底
    if i % 2 == 0:
        d.rounded_rectangle([80, y - 8, 2120, y + 108], radius=20, fill=(247, 243, 238))
    # 左侧药丸
    d.rounded_rectangle([110, y, 610, y + 100], radius=22, fill=(255, 255, 255), outline=color, width=5)
    d.ellipse([135, cy - 12, 159, cy + 12], fill=color)
    text(180, cy - 26, left, 30, (50, 50, 60), True)
    text(180, cy + 6, sig, 24, (110, 105, 115))
    # 连线
    d.line([(640, cy), (1520, cy)], fill=color, width=12)
    # 箭头
    d.polygon([(1520, cy - 16), (1560, cy), (1520, cy + 16)], fill=color)
    # 线中间的说明
    text(1080, cy - 44, f"{left.split()[1]}  →  {right.split('·')[1].strip()}", 20, color, True, anchor="mm")
    # 右侧药丸
    d.rounded_rectangle([1580, y, 2100, y + 100], radius=22, fill=(255, 255, 255), outline=color, width=5)
    text(1840, cy - 26, right.split("·")[0].strip(), 28, (55, 55, 65), True, anchor="mm")
    text(1840, cy + 8, right.split("·")[1].strip(), 24, color, True, anchor="mm")
    # 分组标签
    if i == 0 or i == 4:
        kind_name = "接 RP2040（4 根）" if kind == "r" else "接 USB-C（4 根）"
        d.rounded_rectangle([80, y - 40, 400, y - 2], radius=14,
                            fill=(214, 236, 255) if kind == "r" else (255, 228, 214))
        text(100, y - 34, kind_name, 22, (60, 80, 140) if kind == "r" else (170, 100, 70), True)

# 底部提示
text(110, 1310, "线色：绿=GND   红=+5V / UART RX   橙=UART TX   紫=RESET   灰=D-   绿=D+", 22, (80, 75, 85))
text(110, 1352, "焊前万用表：2 与 A5 都通 GND；7/8/9 与相邻焊盘不短路；1/3/4/5/6/10/14 不要接（10 是 3.3V 输出）。", 22, (180, 40, 40), True)
text(110, 1394, "RP2040 的 5V/3V3 不要接相机；相机自己的 USB-C 留空；带电不要插拔 Multi。", 22, (180, 40, 40), True)
text(110, 1446, "接好后：① RP2040 刷 uart_boot.ino.uf2  ② 两条 USB 接电脑  ③ 打开 A7R5Rescue.exe 点「检查连接」", 22, (60, 90, 150))

# 角落的小鱼
def fish(x, y, s=0.8):
    fw, fh = int(150 * s), int(90 * s)
    d.polygon([(x - fw // 2, y), (x - fw // 2 - int(50 * s), y - int(45 * s)),
               (x - fw // 2 - int(50 * s), y + int(45 * s))], fill=(90, 170, 235), outline=(40, 100, 180))
    d.ellipse([x - fw // 2, y - fh // 2, x + fw // 2, y + fh // 2], fill=(110, 190, 250), outline=(40, 100, 180), width=3)
    d.ellipse([x - fw // 4, y, x + fw // 3, y + fh // 3], fill=(215, 240, 255))
    d.polygon([(x - int(18 * s), y - fh // 2), (x + int(18 * s), y - fh // 2), (x, y - fh // 2 - int(26 * s))],
              fill=(90, 170, 235), outline=(40, 100, 180))
    d.ellipse([x + int(26 * s), y - int(20 * s), x + int(52 * s), y + int(6 * s)], fill=(255, 255, 255), outline=(40, 100, 180), width=2)
    d.ellipse([x + int(37 * s), y - int(13 * s), x + int(46 * s), y - int(4 * s)], fill=(40, 50, 70))
    d.ellipse([x + int(28 * s), y + int(10 * s), x + int(46 * s), y + int(22 * s)], fill=(255, 180, 200))
    d.arc([x + int(50 * s), y + int(2 * s), x + int(66 * s), y + int(18 * s)], 0, 180, fill=(40, 100, 180), width=3)


fish(2020, 60, 0.85)

out = r"D:\A7R5\A7R5-RESCUE\A7R5_救砖接线图.png"
img.save(out, "PNG")
print("saved", out, img.size)
