"""Windows fastboot 客户端（pyusb），替代 a7r5 项目里的 macOS IOKit 小程序。

设备：VID 0x18d1 / PID 0x4ee0，接口 class 255 / subclass 66 / protocol 3。
协议与 native/read_fastboot_usb.c、write_slots_usb.c 一致：

  getvar:<name>                   -> OKAY<value>
  oem partition                   -> INFO 列表 + OKAY
  oem partition dump nflasha2     -> OKAY（准备数据）
  upload                          -> DATA<8hex> + <total> 字节 + OKAY
  download:<8hex size>            -> DATA<8hex size> + 主机发数据 + OKAY
  flash:<partition>               -> OKAY

依赖：pyusb + libusb（Windows 需先用 Zadig 给 18d1:4ee0 装 WinUSB 驱动）。
"""
from __future__ import annotations

import struct
import sys
import time
from pathlib import Path

import usb.core
import usb.util

VID, PID = 0x18D1, 0x4EE0
INTERFACE = (255, 66, 3)
CHUNK = 64 * 1024
TIMEOUT = 5000


class FastbootError(RuntimeError):
    pass


class Fastboot:
    def __init__(self):
        backend = None
        try:
            import libusb_package

            backend = libusb_package.get_libusb1_backend()
        except Exception:
            pass
        self.dev = usb.core.find(idVendor=VID, idProduct=PID, backend=backend)
        if self.dev is None:
            raise FastbootError("未找到 fastboot 设备 18d1:4ee0（相机没进 fastboot，或驱动没装）")
        iface = None
        for cfg in self.dev:
            for it in cfg:
                if (it.bInterfaceClass, it.bInterfaceSubClass, it.bInterfaceProtocol) == INTERFACE:
                    iface = it
        if iface is None:
            raise FastbootError("未找到 255/66/3 接口（设备可能不是 fastboot 模式）")
        try:
            self.dev.set_configuration()
        except usb.core.USBError:
            pass
        try:
            usb.util.claim_interface(self.dev, iface.bInterfaceNumber)
        except usb.core.USBError as exc:
            raise FastbootError(
                "无法占用接口：请用 Zadig 给 18d1:4ee0 安装 WinUSB 驱动后重试"
            ) from exc
        self.iface = iface
        self.ep_in = self._find(usb.util.ENDPOINT_IN)
        self.ep_out = self._find(usb.util.ENDPOINT_OUT)
        if self.ep_in is None or self.ep_out is None:
            raise FastbootError("找不到 bulk 端点")

    def _find(self, direction):
        for ep in self.iface:
            if (usb.util.endpoint_direction(ep.bEndpointAddress) == direction
                    and usb.util.endpoint_type(ep.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK):
                return ep
        return None

    # ---- 低层 ----
    def _read(self, size=CHUNK):
        return bytes(self.ep_in.read(size, timeout=TIMEOUT))

    def _write(self, data: bytes):
        self.ep_out.write(data, timeout=TIMEOUT)

    def _reply(self):
        raw = self._read(65536)
        if len(raw) < 4:
            raise FastbootError(f"应答过短：{raw!r}")
        return raw

    # ---- 命令 ----
    def command(self, text: str, upload_path: Path | None = None) -> bytes:
        """发一条命令并处理应答；upload_path 非空时把 DATA 落到文件。"""
        self._write(text.encode())
        downloading = False
        staged = b""
        for _ in range(256):
            raw = self._reply()
            head = raw[:4]
            if head == b"OKAY":
                return raw[4:]
            if head == b"FAIL":
                raise FastbootError(f"fastboot FAIL：{raw[4:].decode('latin1')}")
            if head == b"INFO":
                print(raw[4:].decode("latin1"), flush=True)
                continue
            if head == b"DATA" and len(raw) == 12:
                total = int(raw[4:12], 16)
                if upload_path is not None:
                    done = 0
                    with upload_path.open("wb") as f:
                        while done < total:
                            chunk = self._read(min(CHUNK, total - done))
                            if not chunk:
                                raise FastbootError("上传数据中断")
                            f.write(chunk)
                            done += len(chunk)
                    print(f"SAVED {total} bytes {upload_path}", flush=True)
                    continue
                raise FastbootError("收到非预期 DATA")
            raise FastbootError(f"未知应答：{raw!r}")

    def getvar(self, name: str) -> str:
        return self.command(f"getvar:{name}").decode("latin1")

    def oem(self, args: str) -> None:
        self.command(f"oem {args}")

    def upload(self, prepare_cmd: str, path: Path) -> None:
        """先发准备命令（如 oem partition dump ...），再 upload 收数据。"""
        self.command(prepare_cmd)
        self.command("upload", upload_path=path)

    def download(self, data: bytes) -> None:
        self._write(f"download:{len(data):08x}".encode())
        raw = self._reply()
        if not raw.startswith(b"DATA") or len(raw) != 12:
            raise FastbootError(f"download 未进入 DATA：{raw!r}")
        if int(raw[4:12], 16) != len(data):
            raise FastbootError("download 长度与设备不一致")
        for pos in range(0, len(data), CHUNK):
            self._write(data[pos:pos + CHUNK])
        raw = self._reply()
        if not raw.startswith(b"OKAY"):
            raise FastbootError(f"download 失败：{raw!r}")

    def flash(self, partition: str, data: bytes) -> None:
        self.download(data)
        raw = self.command(f"flash:{partition}")
        print(f"flash:{partition} OK", flush=True)

    def close(self):
        try:
            usb.util.release_interface(self.dev, self.iface.bInterfaceNumber)
        except usb.core.USBError:
            pass


def probe():
    """只读探测：版本 + 分区表。"""
    fb = Fastboot()
    try:
        print("version:", fb.getvar("version"))
        print("--- oem partition ---")
        fb.command("oem partition")
    finally:
        fb.close()


if __name__ == "__main__":
    try:
        probe()
    except FastbootError as exc:
        print("ERROR:", exc)
        sys.exit(1)
