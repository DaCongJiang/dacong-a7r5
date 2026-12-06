"""Windows 串口（COMx）最小实现，不依赖 pyserial。

用于 RP2040 桥（USB CDC）。115200 8N1、无流控、带超时的读写。
DCB 按 Win32 结构体逐字段定义（旧版手写偏移是错的，会导致端口配置异常）。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import time

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class DCB(ctypes.Structure):
    _fields_ = [
        ("DCBlength", wt.DWORD),
        ("BaudRate", wt.DWORD),
        ("Flags", wt.DWORD),      # fBinary:1, fParity:1, ...
        ("wReserved", wt.WORD),
        ("XonLim", wt.WORD),
        ("XoffLim", wt.WORD),
        ("ByteSize", wt.BYTE),
        ("Parity", wt.BYTE),
        ("StopBits", wt.BYTE),
        ("XonChar", ctypes.c_char),
        ("XoffChar", ctypes.c_char),
        ("ErrorChar", ctypes.c_char),
        ("EofChar", ctypes.c_char),
        ("EvtChar", ctypes.c_char),
        ("wReserved1", wt.WORD),
    ]


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [
        ("ReadIntervalTimeout", wt.DWORD),
        ("ReadTotalTimeoutMultiplier", wt.DWORD),
        ("ReadTotalTimeoutConstant", wt.DWORD),
        ("WriteTotalTimeoutMultiplier", wt.DWORD),
        ("WriteTotalTimeoutConstant", wt.DWORD),
    ]


class ComError(RuntimeError):
    pass


class SerialPort:
    def __init__(self, name: str, baud: int = 115200):
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k32.CreateFileW.restype = ctypes.c_void_p
        self.k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
                                         wt.DWORD, wt.DWORD, ctypes.c_void_p]
        self.k32.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.DWORD,
                                      ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
        self.k32.WriteFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.DWORD,
                                       ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
        self.k32.CloseHandle.argtypes = [ctypes.c_void_p]

        path = name if name.startswith("\\\\.\\") else "\\\\.\\" + name
        self.h = self.k32.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 0, None,
                                      OPEN_EXISTING, 0, None)
        if not self.h or self.h == INVALID_HANDLE_VALUE:
            raise ComError(f"打不开串口 {name}（错误 {ctypes.get_last_error()}）")

        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        if not self.k32.GetCommState(self.h, ctypes.byref(dcb)):
            raise ComError("GetCommState 失败")
        dcb.BaudRate = baud
        dcb.Flags = 1              # fBinary=1, 其余清零
        dcb.ByteSize = 8
        dcb.Parity = 0             # NOPARITY
        dcb.StopBits = 0           # ONESTOPBIT
        if not self.k32.SetCommState(self.h, ctypes.byref(dcb)):
            raise ComError("SetCommState 失败")

        to = COMMTIMEOUTS(0xFFFFFFFF, 100, 100, 0, 5000)
        if not self.k32.SetCommTimeouts(self.h, ctypes.byref(to)):
            raise ComError("SetCommTimeouts 失败")
        self.k32.PurgeComm(self.h, 0x0004 | 0x0008)
        # 关键：Assert DTR/RTS，很多 Arduino CDC 固件只在 DTR 有效时才处理数据
        SETDTR = 5
        SETRTS = 3
        self.k32.EscapeCommFunction(self.h, SETDTR)
        self.k32.EscapeCommFunction(self.h, SETRTS)
        import time as _t

        _t.sleep(0.3)
        self.name = name

    def write(self, data: bytes) -> int:
        buf = ctypes.create_string_buffer(bytes(data), len(data))
        written = wt.DWORD(0)
        if not self.k32.WriteFile(self.h, buf, len(data), ctypes.byref(written), None):
            raise ComError(f"WriteFile 失败（错误 {ctypes.get_last_error()}）")
        return written.value

    def read(self, size: int, timeout: float = 1.0) -> bytes:
        deadline = time.monotonic() + timeout
        out = bytearray()
        while len(out) < size and time.monotonic() < deadline:
            buf = ctypes.create_string_buffer(min(size - len(out), 65536))
            got = wt.DWORD(0)
            if not self.k32.ReadFile(self.h, buf, len(buf), ctypes.byref(got), None):
                raise ComError(f"ReadFile 失败（错误 {ctypes.get_last_error()}）")
            if got.value:
                out += buf.raw[:got.value]
        return bytes(out)

    def flush_input(self) -> None:
        self.k32.PurgeComm(self.h, 0x0008)

    def close(self) -> None:
        if getattr(self, "h", None):
            self.k32.CloseHandle(self.h)
            self.h = None
