"""A7R5 救砖接线图 v4：按实物画（Multi 公头 / Picoduino UNO / USB-C 母座）。"""
from PIL import Image, ImageDraw, ImageFont

W, H = 2200, 1500
img = Image.new("RGB", (W, H), (255, 251, 246))
d = ImageDraw.Draw(img)
FONT = r"C:\Windows\Fonts\msyh.ttc"
BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def f(s, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, s)


def text(x, y, s, size=22, color=(25, 25, 30), bold=False, anchor=None):
    d.text((x, y), s, font=f(size, bold), fill=color, anchor=anchor)


def pcb(x1, y1, x2, y2, color=(30, 90, 170), radius=18, outline=(10, 40, 90)):
    d.rounded_rectangle([x1, y1, x2, y2], radius=radius, fill=color, outline=outline, width=3)


def pad(x, y, color, r=9, ring=None):
    d.ellipse([x - r, y - r, x + r, y + r], fill=color, outline=(15, 15, 15), width=2)
    if ring:
        d.ellipse([x - r - 6, y - r - 6, x + r + 6, y + r + 6], outline=ring, width=4)


def wire(points, color, width=6):
    d.line(points, fill=color, width=width, joint="curve")


# ================= 标题 =================
text(60, 24, "A7R5 救砖接线图 · 可爱版", 42, (70, 90, 150), True)
text(60, 82, "跟着小鱼接，一根都不会错～  (^_^)", 23, (160, 120, 140))


# ---- 柔和面板 ----
def soft_panel(x1, y1, x2, y2, fill):
    d.rounded_rectangle([x1 + 8, y1 + 10, x2 + 8, y2 + 10], radius=36, fill=(238, 228, 222))
    d.rounded_rectangle([x1, y1, x2, y2], radius=36, fill=fill, outline=(255, 255, 255), width=9)

soft_panel(100, 150, 520, 1080, (224, 247, 234))
soft_panel(730, 150, 1420, 1150, (219, 236, 255))
soft_panel(1450, 650, 2030, 1180, (255, 231, 215))

# 背景点点
import random
random.seed(11)
for _ in range(120):
    x, y = random.randint(0, W), random.randint(0, H)
    c = random.choice([(255, 214, 224), (214, 236, 255), (255, 243, 200), (220, 245, 230)])
    r = random.randint(3, 8)
    d.ellipse([x - r, y - r, x + r, y + r], fill=c)

# ================= Multi 15pin 公头 =================

# 插头外壳
d.rounded_rectangle([210, 200, 400, 310], radius=14, fill=(40, 40, 45), outline=(10, 10, 10), width=3)
d.rectangle([250, 160, 360, 210], fill=(60, 60, 68), outline=(20, 20, 20), width=2)
# 绿色 PCB
pcb(150, 300, 470, 1010, (36, 130, 70), 12, (10, 70, 30))
text(172, 312, "Multi 15pin 公头 · 15 个焊盘", 20, (255, 255, 255), True)

# 左列：9 8 7 6 5 4 3 2
left = ["9", "8", "7", "6", "5", "4", "3", "2"]
right = ["1", "A5", "A4", "A3", "A2", "A1", "10"]
USED_LEFT = {"9": (140, 60, 180), "8": (210, 130, 20), "7": (200, 60, 60), "2": (40, 130, 40)}
USED_RIGHT = {"A1": (200, 40, 40), "A2": (130, 130, 130), "A3": (40, 160, 60), "A5": (40, 130, 40)}
pos = {}
for i, name in enumerate(left):
    x, y = 230, 390 + i * 70
    pad(x, y, (200, 200, 200), 13, USED_LEFT.get(name))
    text(x, y, name, 18, (20, 20, 20), True, anchor="mm")
    pos["L" + name] = (x, y)
for i, name in enumerate(right):
    x, y = 400, 390 + i * 70
    pad(x, y, (200, 200, 200), 13, USED_RIGHT.get(name))
    text(x - 22, y, name, 19, (250, 250, 250), True, anchor="rm")
    pos["R" + name] = (x, y)

# ================= RP2040 板 =================
text(760, 150, "RP2040 开发板（Picoduino UNO）", 26, (20, 20, 30), True)
pcb(760, 185, 1380, 1080, (28, 92, 175), 22, (8, 40, 90))
text(800, 200, "Picoduino UNO", 26, (240, 245, 255), True)

# 左侧模拟口：26 27 28 29 14 15
analog = ["26", "27", "28", "29", "14", "15"]
USED_BOARD = {"27": (140, 60, 180), "28": (200, 60, 60), "29": (210, 130, 20)}
bpos = {}
for i, name in enumerate(analog):
    x, y = 790, 700 + i * 60
    pad(x, y, (230, 200, 60), 11, USED_BOARD.get(name))
    text(x + 26, y - 13, name, 20, (255, 255, 255), True)
    bpos[name] = (x, y)

# 左上电源/控制排
power = ["5V", "RESET", "3.3V", "5V", "GND"]
for i, name in enumerate(power):
    x, y = 790, 270 + i * 55
    pad(x, y, (230, 200, 60), 10, (40, 130, 40) if name == "GND" else None)
    text(x + 24, y - 12, name, 18, (255, 255, 255))
    if name == "GND":
        bpos["GND"] = (x, y)

# 中部芯片与按键
d.rounded_rectangle([1000, 430, 1180, 600], radius=8, fill=(20, 20, 22), outline=(0, 0, 0), width=3)
text(1015, 500, "RP2040", 24, (230, 230, 230), True)
d.ellipse([890, 430, 960, 500], fill=(200, 200, 205), outline=(90, 90, 90), width=2)
text(880, 510, "BOOT", 18, (255, 255, 255))
d.ellipse([1220, 430, 1290, 500], fill=(200, 200, 205), outline=(90, 90, 90), width=2)
text(1210, 510, "RESET", 18, (255, 255, 255))
# USB-C（板底）
d.rounded_rectangle([1030, 1040, 1150, 1080], radius=8, fill=(180, 180, 190), outline=(60, 60, 70), width=3)
text(800, 1092, "板载 USB-C → 电脑 USB1", 19, (40, 40, 60), True)

# ================= USB-C 母座 =================
text(1480, 700, "USB-C 母座（4 焊盘）", 26, (20, 20, 30), True)
pcb(1480, 740, 1980, 1120, (36, 130, 70), 14, (10, 70, 30))
upads = [("5V", 860, (200, 40, 40)), ("D-", 920, (130, 130, 130)),
         ("D+", 980, (40, 160, 60)), ("GND", 1040, (40, 130, 40))]
upos = {}
for name, y, color in upads:
    pad(1530, y, (220, 220, 220), 12, color)
    text(1560, y - 14, name, 22, (255, 255, 255), True)
    upos[name] = (1530, y)
text(1610, 1060, "接电脑 USB2（Zadig 装 WinUSB）", 19, (240, 240, 255))

# ================= 连线：Multi → 板 =================
wire([pos["L2"], (560, pos["L2"][1]), (560, 520), (700, 520), (700, bpos["GND"][1]), bpos["GND"]], (40, 130, 40))
wire([pos["L7"], (560, pos["L7"][1]), (560, 640), (700, 640), (700, bpos["28"][1]), bpos["28"]], (200, 60, 60))
wire([pos["L8"], (560, pos["L8"][1]), (560, 700), (700, 700), bpos["29"]], (210, 130, 20))
wire([pos["L9"], (560, pos["L9"][1]), (560, 580), (700, 580), (700, bpos["27"][1]), bpos["27"]], (140, 60, 180))

# ================= 连线：Multi → USB =================
wire([pos["RA1"], (540, pos["RA1"][1]), (540, 1160), (1400, 1160), (1400, upos["5V"][1]), upos["5V"]], (200, 40, 40))
wire([pos["RA2"], (520, pos["RA2"][1]), (520, 1200), (1420, 1200), (1420, upos["D-"][1]), upos["D-"]], (130, 130, 130))
wire([pos["RA3"], (500, pos["RA3"][1]), (500, 1240), (1440, 1240), (1440, upos["D+"][1]), upos["D+"]], (40, 160, 60))
wire([pos["RA5"], (480, pos["RA5"][1]), (480, 1280), (1460, 1280), (1460, upos["GND"][1]), upos["GND"]], (40, 130, 40))

# ================= 底部说明 =================
text(60, 1340, "线色：绿=GND   红=+5V / UART RX   橙=UART TX   紫=RESET   灰=D-   绿=D+", 22, (60, 60, 70))
text(60, 1382, "焊前万用表：2 与 A5 都通 GND；7/8/9 与相邻焊盘不短路；1/3/4/5/6/10/14 不要接（10 是 3.3V 输出）。", 22, (180, 30, 30), True)
text(60, 1424, "RP2040 的 5V/3V3 不要接相机；相机自己的 USB-C 留空；带电不要插拔 Multi。", 22, (180, 30, 30), True)


# ---- 小鱼 ----
def fish(x, y, s=1.0):
    fw, fh = int(150 * s), int(90 * s)
    d.polygon([(x - fw // 2, y), (x - fw // 2 - int(50 * s), y - int(45 * s)),
               (x - fw // 2 - int(50 * s), y + int(45 * s))], fill=(90, 170, 235), outline=(40, 100, 180))
    d.ellipse([x - fw // 2, y - fh // 2, x + fw // 2, y + fh // 2], fill=(110, 190, 250), outline=(40, 100, 180), width=3)
    d.ellipse([x - fw // 4, y, x + fw // 3, y + fh // 3], fill=(215, 240, 255))
    d.polygon([(x - int(20 * s), y - fh // 2), (x + int(20 * s), y - fh // 2), (x, y - fh // 2 - int(28 * s))],
              fill=(90, 170, 235), outline=(40, 100, 180))
    d.ellipse([x + int(28 * s), y - int(22 * s), x + int(56 * s), y + int(6 * s)], fill=(255, 255, 255), outline=(40, 100, 180), width=2)
    d.ellipse([x + int(40 * s), y - int(14 * s), x + int(50 * s), y - int(4 * s)], fill=(40, 50, 70))
    d.ellipse([x + int(30 * s), y + int(12 * s), x + int(50 * s), y + int(24 * s)], fill=(255, 180, 200))
    d.arc([x + int(52 * s), y + int(2 * s), x + int(70 * s), y + int(20 * s)], 0, 180, fill=(40, 100, 180), width=3)

fish(1720, 330, 1.0)
text(1520, 395, "蓝色大肥鱼说：这样接就对啦～", 26, (70, 90, 150), True)
text(1520, 435, "（焊前记得用万用表测一遍哦 >_<）", 21, (170, 130, 150))

for (hx, hy, hs) in [(1300, 1300, 18), (1400, 1350, 13), (1650, 1290, 16)]:
    d.ellipse([hx - hs, hy - hs, hx, hy], fill=(255, 160, 190))
    d.ellipse([hx, hy - hs, hx + hs, hy], fill=(255, 160, 190))
    d.polygon([(hx - hs, hy), (hx + hs, hy), (hx, hy + hs * 1.4)], fill=(255, 160, 190))

out = r"D:\A7R5\A7R5-RESCUE\A7R5_救砖接线图.png"
img.save(out, "PNG")
print("saved", out, img.size)
