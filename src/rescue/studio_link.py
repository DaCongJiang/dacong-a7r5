"""定位并启动 A7R5 Studio（打包 / 通用密钥工作台）。

Studio 的 engine 以独立进程运行（bootstrap.py），GUI 是 tkinter。
这里先做"调用入口"，后续可把打包/密钥流程直接嵌进本工具。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

CANDIDATES = [
    Path(r"D:\A7R5\release\A7R5-Studio-Setup-portable\A7R5-Studio-Setup\A7R5Studio"),
    Path(r"D:\A7R5\A7R5Studio"),
]


def find_studio() -> Path | None:
    for base in CANDIDATES:
        app = base / "app" / "studio.pyw"
        engine = base / "engine" / "python" / "python.exe"
        if app.exists() and engine.exists():
            return base
    return None


def launch() -> str:
    base = find_studio()
    if base is None:
        raise RuntimeError(
            "找不到 A7R5 Studio。请确认它在：\n"
            r"D:\A7R5\release\A7R5-Studio-Setup-portable\A7R5-Studio-Setup\A7R5Studio"
        )
    app = base / "app" / "studio.pyw"
    py = base / "engine" / "python" / "python.exe"
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    subprocess.Popen([str(py), str(app)], cwd=str(base), creationflags=flags)
    return f"{base}"
