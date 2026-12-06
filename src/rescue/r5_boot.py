"""Windows 端 RP2040 桥接客户端（A7R5 BootROM RAM 引导）。

协议与 a7r5-fastboot/r5_fastboot.py 完全一致：
  主机 -> 桥: <B code><H len><data>
  桥 -> 主机: <B event><H len><content>   (0x81 ACK / 0x82 error / 0x83 UART RX)
  code: 1=版本  2=复位脉冲  3=复位电平  4=发送一条引导记录  5=设置波特率

本文件只做两件事：
  1. 由相机载荷 fastboot.bin 生成 64 条 BootROM 引导记录，并校验公开摘要；
  2. 通过 COMx 把记录发给 RP2040 桥，完成复位 + 灌载。

用法：
  python r5_boot.py --payload assets/fastboot.bin --port COM5 --log uart.bin
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import sys
import time
import zlib
from pathlib import Path

PAYLOAD_SHA = "330ac322bd0e40a7bb4974f69a2667e7d59a25e59c1322339690f30a3ceadbdc"
RECORDS_SHA = "3604be189345d85deb701d22f145b8b7a28d606186ec287751a677ccbb9c2ebb"
UART_READY = b"[mira] fastboot ready"
MAX_FRAME = 4096
START = 0xFE020000


class BootError(RuntimeError):
    pass


def _frame(kind: int, value: int, data: bytes = b"") -> bytes:
    body = struct.pack("<IHI", 10 + len(data), kind, value) + data
    return body + struct.pack("<I", zlib.crc32(body))


def boot_records(payload: bytes) -> tuple[bytes, ...]:
    """与公开参考一致的 64 条记录；摘要不符则拒绝。"""
    out = [_frame(0x123, 0)]
    for offset in range(0, len(payload), 512):
        out.append(_frame(1, START + offset, payload[offset:offset + 512]))
    token = struct.pack("<I", 0xDEADBEEF)
    out.append(_frame(1, 0xFE02F398, token + struct.pack("<I", zlib.crc32(token) ^ 0xFFFFFFFF)))
    out.append(_frame(0xFFFF, START))
    out.append(_frame(0, 0xDEADBEEF))
    out.append(_frame(0x123, 0))
    records = tuple(out)
    if len(records) != 64:
        raise BootError(f"记录条数异常: {len(records)}")
    if hashlib.sha256(b"".join(records)).hexdigest() != RECORDS_SHA:
        raise BootError("引导记录摘要与公开参考不一致")
    return records


def load_payload(path: Path) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PAYLOAD_SHA:
        raise BootError("fastboot.bin 摘要不符（应为 330ac322…）")
    return data


class Bridge:
    """RP2040 串口桥；Windows 用 serial_com，其他平台回退 pyserial。"""

    def __init__(self, port: str, baud: int = 115200):
        try:
            from serial_com import SerialPort

            self.ser = SerialPort(port, baud)
            self._read_fn = self.ser.read
            self._write_fn = self.ser.write
        except ImportError:
            import serial  # 装了 pyserial 时

            self.ser = serial.Serial(port, baud, timeout=1, write_timeout=1)
            self._read_fn = lambda n, timeout: self.ser.read(n) if self.ser.timeout == timeout else self.ser.read(n)
            self._write_fn = self.ser.write
        self.uart = bytearray()

    def close(self) -> None:
        self.ser.close()

    def _read(self, n: int, deadline: float) -> bytes:
        data = bytearray()
        while len(data) < n:
            left = deadline - time.monotonic()
            if left <= 0:
                raise BootError("RP2040 应答超时")
            data.extend(self._read_fn(n - len(data), left))
        return bytes(data)

    def command(self, code: int, data: bytes = b"") -> bytes:
        packet = struct.pack("<BH", code, len(data)) + data
        if self._write_fn(packet) != len(packet):
            raise BootError("串口写入不完整")
        deadline = time.monotonic() + 1.0
        while True:
            event, length = struct.unpack("<BH", self._read(3, deadline))
            if length > MAX_FRAME:
                raise BootError("应答长度异常")
            content = self._read(length, deadline)
            if event == 0x81:
                if code != 1 and content:
                    raise BootError("ACK 携带非预期内容")
                return content
            if event == 0x82:
                raise BootError(f"桥返回错误: {content!r}")
            if event == 0x83:
                self.uart.extend(content)
                continue
            raise BootError(f"未知事件: {event:#x}")

    def drain_uart(self) -> bytes:
        self.uart.extend(self._read_available())
        out, self.uart = bytes(self.uart), bytearray()
        return out

    def _read_available(self) -> bytes:
        return self._read_fn(65536, 0.0)


def start_ram(bridge: Bridge, records: tuple[bytes, ...], log) -> None:
    version = bridge.command(1)
    if not version.startswith(b"uart_boot "):
        raise BootError(f"RP2040 桥接版本不符：{version!r}")
    bridge.command(2)          # 复位脉冲
    bridge.command(3, b"\x01")  # 保持复位
    time.sleep(0.5)
    for record in records:
        bridge.command(4, record)
        time.sleep(0.0144)
    bridge.command(3, b"\x00")  # 释放复位
    bridge.command(5, struct.pack("<I", 115200))
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        chunk = bridge.drain_uart()
        if chunk:
            log.write(chunk)
            log.flush()
        if UART_READY in getattr(log, "_all", b"") or UART_READY in chunk:
            print("UART: fastboot ready")
            return
        time.sleep(0.05)
    raise BootError("20 秒内未看到 [mira] fastboot ready")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--payload", type=Path, default=Path("assets/fastboot.bin"))
    ap.add_argument("--port", required=True, help="RP2040 的 COM 口，例如 COM5")
    ap.add_argument("--log", type=Path, default=Path("uart.bin"))
    args = ap.parse_args(argv)

    payload = load_payload(args.payload)
    records = boot_records(payload)
    print(f"payload {len(payload)} B, records {len(records)} 条, 摘要校验通过")
    bridge = Bridge(args.port)
    try:
        with args.log.open("wb") as log:
            start_ram(bridge, records, log)
    finally:
        bridge.close()
    print("RAM 引导完成；接下来用 fastboot 连接相机（18d1:4ee0）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
