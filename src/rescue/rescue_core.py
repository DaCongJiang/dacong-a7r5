"""救砖核心逻辑（2026-11-20 实机验证）。

包含：
- FAT12 解析与 /updater/dat4 触发位修补
- 原项目 sparse 格式（512B 块 + DONT_CARE 全覆盖）
- 写入 + 全量回读校验 + 差异重写

已在 ILCE-7RM5 上实测：4.59 砖机 → 触发 → SD 卡 4.01 包 → 正常开机。
"""
from __future__ import annotations

import struct

BLK = 512
TRIGGER_VERSION = b"\x00\x00"


class Fat12:
    def __init__(self, img: bytes):
        assert len(img) > 4096 and img[510:512] == b"\x55\xaa", "不是 FAT 镜像"
        self.img = img
        self.bps = struct.unpack_from("<H", img, 11)[0]
        self.spc = img[13]
        self.rsvd = struct.unpack_from("<H", img, 14)[0]
        self.nfats = img[16]
        self.rootent = struct.unpack_from("<H", img, 17)[0]
        self.fatsz = struct.unpack_from("<H", img, 22)[0]
        self.fat_off = self.rsvd * self.bps
        self.root_off = (self.rsvd + self.nfats * self.fatsz) * self.bps
        self.data_off = self.root_off + self.rootent * 32
        self.cluster_bytes = self.spc * self.bps

    def next_cluster(self, c: int) -> int:
        o = self.fat_off + c * 3 // 2
        v = self.img[o] | (self.img[o + 1] << 8)
        return (v >> 4) if (c & 1) else (v & 0xFFF)

    def chain(self, c: int):
        out, seen = [], set()
        while 2 <= c < 0xFF8 and c not in seen:
            seen.add(c)
            out.append(c)
            c = self.next_cluster(c)
        return out

    def cluster_off(self, c: int) -> int:
        return self.data_off + (c - 2) * self.cluster_bytes

    def entries(self, buf: bytes, base: int):
        out = []
        for i in range(0, len(buf), 32):
            e = buf[i:i + 32]
            if len(e) < 32 or e[0] == 0:
                break
            if e[0] == 0xE5 or e[11] & 0x0F == 0x0F:
                out.append(None)
                continue
            out.append((e[:11].decode("latin1").rstrip(), e[11],
                        struct.unpack_from("<H", e, 26)[0],
                        struct.unpack_from("<I", e, 28)[0], base + i))
        return out

    def root_entries(self):
        return self.entries(self.img[self.root_off:self.root_off + self.rootent * 32], self.root_off)

    def find(self, name: str):
        for e in self.root_entries():
            if e and e[0].upper() == name.upper():
                return e
        return None

    def dir_bytes(self, cluster: int) -> bytes:
        return b"".join(self.img[self.cluster_off(c):self.cluster_off(c) + self.cluster_bytes]
                        for c in self.chain(cluster))


def make_trigger(img: bytes) -> bytes:
    """dat4 -> 00 00，并确保 /updater 下有 MODE / MODE5 空文件。返回新镜像。"""
    fat = Fat12(img)
    up = fat.find("UPDATER")
    if up is None:
        raise ValueError("找不到 /updater")
    up_cluster = up[2]
    up_buf = fat.dir_bytes(up_cluster)
    up_base = fat.cluster_off(up_cluster)
    ents = fat.entries(up_buf, up_base)
    names = {e[0].upper() for e in ents if e}

    data = bytearray(img)
    dat4 = [e for e in ents if e and e[0].upper() == "DAT4"]
    if not dat4:
        raise ValueError("找不到 /updater/dat4")
    name, attr, cl, size, off = dat4[0]
    if size != 2:
        raise ValueError(f"dat4 大小异常：{size}")
    data[fat.cluster_off(cl):fat.cluster_off(cl) + 2] = TRIGGER_VERSION

    free = [up_base + i * 32 for i, e in enumerate(ents)
            if e is None or (i * 32 + 32 <= len(up_buf) and up_buf[i * 32] in (0x00, 0xE5))]

    def entry(name8: str) -> bytearray:
        e = bytearray(32)
        e[0:11] = (name8.upper() + " " * 11)[:11].encode("latin1")
        e[11] = 0x20
        return e

    for want in ("MODE", "MODE5"):
        if want in names:
            continue
        if not free:
            raise ValueError("没有空闲目录项创建 " + want)
        slot = free.pop(0)
        data[slot:slot + 32] = entry(want)
    return bytes(data)


def make_sparse(before: bytes, after: bytes) -> bytes:
    """原项目格式：512B 块、DONT_CARE 全覆盖、≤512KiB。"""
    assert len(before) == len(after) and len(before) % BLK == 0
    blocks = len(before) // BLK
    chunks = []
    pos = 0
    while pos < blocks:
        flag = before[pos * BLK:(pos + 1) * BLK] != after[pos * BLK:(pos + 1) * BLK]
        start = pos
        while pos < blocks and (before[pos * BLK:(pos + 1) * BLK] != after[pos * BLK:(pos + 1) * BLK]) == flag:
            pos += 1
        n = pos - start
        if flag:
            chunks.append(struct.pack("<2H2I", 0xCAC1, 0, n, 12 + n * BLK) + after[start * BLK:pos * BLK])
        else:
            chunks.append(struct.pack("<2H2I", 0xCAC3, 0, n, 12))
    patch = struct.pack("<I4H4I", 0xED26FF3A, 1, 0, 28, 12, BLK, blocks, len(chunks), 0) + b"".join(chunks)
    if len(patch) > 524288:
        raise ValueError(f"sparse 过大：{len(patch)}")
    return patch


def dump_partition(fb, name: str, sectors: int) -> bytes:
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / f"{name}.bin"
        fb.upload(f"oem partition dump {name} 0 {sectors:#x}", p)
        return p.read_bytes()


def write_trigger(fb, log=print, sectors: int = 0xA000) -> dict:
    """完整流程：读 nflasha2 → 修补 → 写 → 回读 → 必要时差异重写。"""
    before = dump_partition(fb, "nflasha2", sectors)
    log(f"读取 nflasha2：{len(before)} 字节")
    after = make_trigger(before)
    patch = make_sparse(before, after)
    log(f"触发位已生成：sparse {len(patch)} 字节")
    fb.flash("nflasha2", patch)
    log("已写入，回读校验…")
    current = dump_partition(fb, "nflasha2", sectors)
    if current == after:
        log("回读一致")
        return {"ok": True, "rounds": 1}
    # 差异重写（处理历史残留）
    for rnd in range(2, 5):
        diff = make_sparse(current, after)
        log(f"第 {rnd} 轮差异写入：{len(diff)} 字节")
        fb.flash("nflasha2", diff)
        current = dump_partition(fb, "nflasha2", sectors)
        if current == after:
            log("回读一致")
            return {"ok": True, "rounds": rnd}
    return {"ok": False, "rounds": 4}
