"""A7R5 Studio 启动器（管理员模式）。"""
import os
import subprocess
import sys
from pathlib import Path

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
STUDIO = next((p / "A7R5Studio" for p in (BASE, BASE.parent) if (p / "A7R5Studio" / "app" / "studio.pyw").exists()), BASE / "A7R5Studio")
PY = STUDIO / "engine" / "python" / "pythonw.exe"
APP = STUDIO / "app" / "studio.pyw"

if not PY.exists() or not APP.exists():
    import tkinter.messagebox as mb

    mb.showerror("启动失败", f"找不到 Studio：\n{PY}\n{APP}")
    sys.exit(1)

flags = 0x08000000 if os.name == "nt" else 0
subprocess.Popen([str(PY), str(APP)], cwd=str(STUDIO), creationflags=flags)
