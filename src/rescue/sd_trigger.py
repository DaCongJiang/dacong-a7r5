"""SD 恢复触发位：把 nflasha2(FAT) 里的 /updater/dat4 置为 0x0000，并补齐 mode/mode5。

机制（来自 a7r5-rea 的 R5 MODE5 触发实现）：
  - dat4 是 2 字节 BCD 版本号（如 4.59 → 0x04 0x59）；
  - 置 0x0000 后，更新器的"包版本 > dat4"比较对任何版本都成立 → 可以刷更低版本；
  - 在 /updater 里创建空文件 mode 与 mode5，让更新器进入 SD 恢复模式。

只改动：dat4 的 2 字节 + /updater 目录里未使用的目录项（用于 mode/mode5）。
"""
from __future__ import annotations

import struct

SECTOR = 512
ATTR_DIR = 0x10
ATTR_ARCHIVE = 0x20


def u16(b, o): return struct.unpack_from("<H", b, o)[0]
def u32(b, o): return struct.unpack_from("<I", b, o)[0]


class Fat:
    def __init__(self, img: bytes):
        assert img[510:512] == b"\x55\xaa", "不是 FAT 镜像"
        self.img = img
        self.bps = u16(img, 11)
        self.spc = img[13]
        self.rsvd = u16(img, 14)
        self.nfats = img[16]
        self.fat_sz = u32(img, 36)
        self.root = u32(img, 44)
        self.fat_off = self.rsvd * self.bps
        self.data_off = (self.rsvd + self.nfats * self.fat_sz) * self.bps
        self.cluster_bytes = self.spc * self.bps

    def cluster_off(self, c: int) -> int:
        return self.data_off + (c - 2) * self.cluster_bytes

    def next_cluster(self, c: int) -> int:
        return u32(self.img, self.fat_off + c * 4) & 0x0FFFFFFF

    def chain(self, c: int):
        out, seen = [], set()
        while 2 <= c < 0x0FFFFFF8 and c not in seen:
            seen.add(c)
            out.append(c)
            c = self.next_cluster(c)
        return out

    def rows(self, cluster: int):
        """返回 (offset, offset_of_32B_row) 列表，包含空闲项。"""
        out = []
        for c in self.chain(cluster):
            base = self.cluster_off(c)
            for i in range(0, self.cluster_bytes, 32):
                out.append(base + i)
        return out

    def listdir(self, cluster: int):
        entries = []
        for off in self.rows(cluster):
            e = self.img[off: off + 32]
            if len(e) < 32 or e[0] == 0x00:
                break
            if e[0] == 0xE5:
                continue
            if e[11] & 0x0F == 0x0F:
                continue
            name = e[:11].decode("latin1")
            if name in (".          ", "..         "):
                continue
            cl = u16(e, 26) | (u16(e, 20) << 16)
            entries.append((name, e[11], cl, u32(e, 28), off))
        return entries

    def find(self, path: str):
        c = self.root
        entry = None
        for part in [p for p in path.strip("/").split("/") if p]:
            match = None
            for name, attr, cl, size, off in self.listdir(c):
                if name.rstrip() == part.upper()[:11] or name.split(".")[0] == part.upper():
                    match = (name, attr, cl, size, off)
                    break
            if match is None:
                return None
            entry = match
            c = entry[2]
        return entry


def _make_entry(name8: str) -> bytearray:
    e = bytearray(32)
    base = name8.upper()
    e[0:11] = (base + " " * 11)[:11].encode("latin1")
    e[11] = ATTR_ARCHIVE
    struct.pack_into("<H", e, 26, 0)   # 空文件：无簇
    struct.pack_into("<I", e, 28, 0)   # 大小 0
    return e


def patch_trigger(img: bytes):
    """返回 (稀疏差异字节, 变化说明) 或 (None, 原因)。"""
    fat = Fat(img)
    dat4 = fat.find("/updater")
    if dat4 is None:
        return None, "找不到 /updater"
    updater_cluster = dat4[2]
    entry = fat.find("/updater/dat4")
    if entry is None:
        return None, "找不到 /updater/dat4"
    off = fat.cluster_off(entry[2])
    current = img[off: off + 2]
    if len(current) != 2:
        return None, "dat4 长度不是 2 字节"
    data = bytearray(img)
    changes = []
    if current != b"\x00\x00":
        data[off: off + 2] = b"\x00\x00"
        changes.append(f"dat4 {current.hex()} -> 0000")

    names = {n.rstrip(): n for n, *_ in fat.listdir(updater_cluster)}
    rows = fat.rows(updater_cluster)
    free = []
    for r in rows:
        if data[r] == 0xE5:
            free.append(r)
    for want in ("MODE", "MODE5"):
        if want in names:
            continue
        if not free:
            return None, "没有空闲目录项可创建 " + want
        r = free.pop(0)
        data[r: r + 32] = _make_entry(want)
        changes.append(f"创建 /updater/{want.lower()}")

    new = bytes(data)
    if new == img:
        return None, "dat4 已是 0000 且 mode/mode5 已存在（无需写入）"
    return make_sparse(img, new), "；".join(changes)


def make_sparse(orig: bytes, new: bytes, block: int = 4096):
    """只把变化的块打成 Android sparse（RAW 块）。"""
    assert len(orig) == len(new) and len(orig) % block == 0
    blocks = len(orig) // block
    chunks = []
    i = 0
    while i < blocks:
        if orig[i * block:(i + 1) * block] != new[i * block:(i + 1) * block]:
            j = i
            while j < blocks and orig[j * block:(j + 1) * block] != new[j * block:(j + 1) * block]:
                j += 1
            chunks.append((i, j))
            i = j
        else:
            i += 1
    out = bytearray()
    out += struct.pack("<IHHHHIII", 0xED26FF3A, 1, 0, 28, 12, block, blocks, len(chunks))
    out += struct.pack("<I", 0)
    for start, end in chunks:
        n = end - start
        out += struct.pack("<HHII", 0xCAC1, 0, n, 12 + n * block)
        out += new[start * block: end * block]
    return bytes(out)
