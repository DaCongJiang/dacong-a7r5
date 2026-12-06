"""A7R5 救砖接线图 · 可爱版（蓝色大肥鱼出品）。"""
from PIL import Image, ImageDraw, ImageFont

W, H = 2000, 1400
FONT = r"C:\Windows\Fonts\msyh.ttc"
BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def f(s, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, s)


img = Image.new("RGB", (W, H), (255, 251, 245))
d = ImageDraw.Draw(img)
# 背景渐变
for y in range(H):
    t = y / H
    r = int(255 - 10 * t)
    g = int(250 - 6 * t)
    b = int(245 + 8 * t)
    d.line([(0, y), (W, y)], fill=(r, g, b))

# 背景点缀
import random

random.seed(7)
for _ in range(90):
    x, y = random.randint(0, W), random.randint(0, H)
    c = random.choice([(255, 214, 224), (214, 236, 255), (255, 243, 200), (220, 245, 230)])
    r = random.randint(3, 9)
    d.ellipse([x - r, y - r, x + r, y + r], fill=c)


def text(x, y, s, size=22, color=(60, 50, 60), bold=False, anchor=None):
    d.text((x, y), s, font=f(size, bold), fill=color, anchor=anchor)


def panel(x1, y1, x2, y2, fill, outline=(255, 255, 255), width=10):
    # 阴影
    d.rounded_rectangle([x1 + 8, y1 + 10, x2 + 8, y2 + 10], radius=40, fill=(236, 226, 220))
    d.rounded_rectangle([x1, y1, x2, y2], radius=40, fill=fill, outline=outline, width=width)


def pad(x, y, color, r=13, label=None, label_pos="right", size=20, dark=(70, 60, 70)):
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255), outline=color, width=6)
    if label:
        if label_pos == "right":
            text(x + r + 8, y, label, size, dark, True, anchor="lm")
        elif label_pos == "left":
            text(x - r - 8, y, label, size, dark, True, anchor="rm")
        else:
            text(x, y, label, size - 2, (255, 255, 255), True, anchor="mm")


def wire(points, color, width=9):
    d.line(points, fill=color, width=width, joint="curve")
    for x, y in (points[0], points[-1]):
        d.ellipse([x - width // 2, y - width // 2, x + width // 2, y + width // 2], fill=color)


def sparkle(x, y, s=14, color=(255, 196, 90)):
    d.line([(x - s, y), (x + s, y)], fill=color, width=4)
    d.line([(x, y - s), (x, y + s)], fill=color, width=4)
    d.line([(x - s * 0.6, y - s * 0.6), (x + s * 0.6, y + s * 0.6)], fill=color, width=3)
    d.line([(x - s * 0.6, y + s * 0.6), (x + s * 0.6, y - s * 0.6)], fill=color, width=3)


# ---------------- 标题 ----------------
text(1000, 40, "A7R5 救砖接线图  (｡•̀ᴗ-)✧", 54, (70, 90, 140), True, anchor="mm")
text(1000, 100, "跟着小鱼接，一根都不会错～", 26, (150, 130, 140), False, anchor="mm")

# ---------------- 左：Multi 公头 ----------------
panel(80, 200, 640, 1120, (223, 247, 233), (255, 255, 255))
text(360, 240, "Multi 15pin 公头", 30, (40, 110, 70), True, anchor="mm")
d.rounded_rectangle([260, 270, 460, 370], radius=20, fill=(120, 120, 130), outline=(255, 255, 255), width=6)
d.rectangle([300, 240, 420, 280], fill=(150, 150, 160), outline=(255, 255, 255), width=4)
d.rounded_rectangle([130, 380, 590, 1060], radius=24, fill=(120, 205, 150), outline=(255, 255, 255), width=8)
text(360, 415, "焊盘面", 24, (255, 255, 255), True, anchor="mm")

left = ["9", "8", "7", "6", "5", "4", "3", "2"]
right = ["1", "A5", "A4", "A3", "A2", "A1", "10"]
col_left = {"9": (185, 120, 235), "8": (245, 165, 70), "7": (240, 105, 115), "2": (90, 190, 130)}
col_right = {"A1": (240, 105, 115), "A2": (160, 160, 175), "A3": (90, 190, 130), "A5": (90, 190, 130)}
pos = {}
for i, name in enumerate(left):
    x, y = 250, 500 + i * 66
    pad(x, y, col_left.get(name, (200, 200, 210)), 15, name, "right", 22, (60, 70, 80))
    pos["L" + name] = (x, y)
for i, name in enumerate(right):
    x, y = 470, 500 + i * 66
    pad(x, y, col_right.get(name, (200, 200, 210)), 15, name, "left", 22, (60, 70, 80))
    pos["R" + name] = (x, y)
text(360, 1030, "（彩色圈 = 要接的脚）", 20, (70, 140, 100), False, anchor="mm")

# ---------------- 中：RP2040 板 ----------------
panel(760, 200, 1440, 1180, (214, 235, 255), (255, 255, 255))
text(1100, 240, "RP2040 · Picoduino UNO", 30, (50, 80, 150), True, anchor="mm")
d.rounded_rectangle([810, 280, 1390, 1120], radius=36, fill=(90, 150, 230), outline=(255, 255, 255), width=8)
text(1100, 320, "Picoduino UNO", 26, (255, 255, 255), True, anchor="mm")

bpos = {}
power = [("5V", 380), ("RESET", 435), ("3.3V", 490), ("5V", 545), ("GND", 600)]
for name, y in power:
    c = (90, 190, 130) if name == "GND" else (200, 200, 210)
    pad(850, y, c, 14, name, "right", 21, (250, 250, 255))
    bpos[name] = (850, y)

analog = [("26", 760), ("27", 820), ("28", 880), ("29", 940), ("14", 1000), ("15", 1060)]
for name, y in analog:
    c = {"27": (185, 120, 235), "28": (240, 105, 115), "29": (245, 165, 70)}.get(name, (200, 200, 210))
    pad(850, y, c, 14, name, "right", 21, (250, 250, 255))
    bpos[name] = (850, y)

d.rounded_rectangle([1030, 560, 1210, 740], radius=16, fill=(60, 60, 75), outline=(255, 255, 255), width=5)
text(1120, 650, "RP2040", 26, (255, 255, 255), True, anchor="mm")
d.ellipse([920, 540, 990, 610], fill=(220, 220, 230), outline=(255, 255, 255), width=4)
text(955, 575, "BOOT", 16, (90, 90, 110), True, anchor="mm")
d.ellipse([1250, 540, 1320, 610], fill=(220, 220, 230), outline=(255, 255, 255), width=4)
text(1285, 575, "RST", 16, (90, 90, 110), True, anchor="mm")
d.rounded_rectangle([1060, 1085, 1160, 1120], radius=10, fill=(230, 230, 240), outline=(255, 255, 255), width=4)
text(1110, 1150, "板载 USB-C → 电脑 USB1", 20, (60, 80, 120), True, anchor="mm")

# ---------------- 右：USB-C ----------------
panel(1500, 260, 1940, 760, (255, 230, 214), (255, 255, 255))
text(1720, 300, "USB-C 母座（4 焊盘）", 28, (180, 100, 70), True, anchor="mm")
d.rounded_rectangle([1530, 340, 1910, 720], radius=28, fill=(140, 215, 165), outline=(255, 255, 255), width=8)
usb = [("5V", 430, (240, 105, 115)), ("D-", 500, (160, 160, 175)), ("D+", 570, (90, 190, 130)), ("GND", 640, (90, 190, 130))]
upos = {}
for name, y, c in usb:
    pad(1600, y, c, 15, name, "right", 24, (60, 70, 80))
    upos[name] = (1600, y)
text(1720, 700, "接电脑 USB2 ～", 21, (180, 100, 70), True, anchor="mm")

# ---------------- 连线 ----------------
def route(start, end, mid_y, color):
    x1, y1 = start
    x2, y2 = end
    wire([(x1, y1), (x1 + 40, mid_y), (x2 - 40, mid_y), (x2, y2)], color)


route(pos["L2"], bpos["GND"], 660, (90, 190, 130))
route(pos["L7"], bpos["28"], 900, (240, 105, 115))
route(pos["L8"], bpos["29"], 960, (245, 165, 70))
route(pos["L9"], bpos["27"], 840, (185, 120, 235))

# Multi → USB：走下方
def route_bottom(start, end, base_y, color, dx):
    x1, y1 = start
    x2, y2 = end
    wire([(x1, y1), (x1 + dx, 1120), (x2 - 60, 1120), (x2 - 60, y2), (x2, y2)], color)


route_bottom(pos["RA1"], upos["5V"], 1120, (240, 105, 115), 30)
route_bottom(pos["RA2"], upos["D-"], 1120, (160, 160, 175), 55)
route_bottom(pos["RA3"], upos["D+"], 1120, (90, 190, 130), 80)
route_bottom(pos["RA5"], upos["GND"], 1120, (90, 190, 130), 105)

# ---------------- 小鱼 ----------------
def fish(x, y, s=1.0, flip=False):
    fw, fh = int(150 * s), int(90 * s)
    # 尾巴
    d.polygon([(x - fw // 2, y), (x - fw // 2 - int(50 * s), y - int(45 * s)),
               (x - fw // 2 - int(50 * s), y + int(45 * s))], fill=(90, 170, 235), outline=(40, 100, 180), width=3)
    # 身体
    d.ellipse([x - fw // 2, y - fh // 2, x + fw // 2, y + fh // 2], fill=(110, 190, 250), outline=(40, 100, 180), width=3)
    # 肚子
    d.ellipse([x - fw // 4, y, x + fw // 3, y + fh // 3], fill=(215, 240, 255))
    # 背鳍
    d.polygon([(x - int(20 * s), y - fh // 2), (x + int(20 * s), y - fh // 2), (x, y - fh // 2 - int(28 * s))],
              fill=(90, 170, 235), outline=(40, 100, 180))
    # 眼睛
    d.ellipse([x + int(28 * s), y - int(22 * s), x + int(56 * s), y + int(6 * s)], fill=(255, 255, 255), outline=(40, 100, 180), width=2)
    d.ellipse([x + int(40 * s), y - int(14 * s), x + int(50 * s), y - int(4 * s)], fill=(40, 50, 70))
    # 腮红
    d.ellipse([x + int(30 * s), y + int(12 * s), x + int(50 * s), y + int(24 * s)], fill=(255, 180, 200))
    # 嘴
    d.arc([x + int(52 * s), y + int(2 * s), x + int(70 * s), y + int(20 * s)], 0, 180, fill=(40, 100, 180), width=3)


fish(300, 1300, 1.1)
text(430, 1280, "蓝色大肥鱼说：这样接就对啦～", 26, (70, 90, 140), True)
text(430, 1318, "（焊前记得万用表测一遍哦 >_<）", 21, (150, 130, 140))
sparkle(650, 1270, 16)
sparkle(760, 1320, 12, (255, 160, 190))

# 小心心
for (hx, hy, hs) in [(1500, 1300, 18), (1560, 1250, 12), (980, 1250, 14)]:
    d.ellipse([hx - hs, hy - hs, hx, hy], fill=(255, 160, 190))
    d.ellipse([hx, hy - hs, hx + hs, hy], fill=(255, 160, 190))
    d.polygon([(hx - hs, hy), (hx + hs, hy), (hx, hy + hs * 1.4)], fill=(255, 160, 190))

out = r"D:\A7R5\A7R5-RESCUE\A7R5_救砖接线图.png"
img.save(out, "PNG")
print("saved", out, img.size)
