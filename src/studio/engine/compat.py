"""Windows 平台适配垫片：仅补齐 POSIX 专有调用，不改变引擎的门禁逻辑。

引擎原本面向 macOS，使用了几项 Windows 上不存在的接口：
  - ``os.O_NOFOLLOW`` / ``os.O_DIRECTORY``（打开标志）
  - ``os.fchmod`` / ``os.chown``（POSIX 权限）
  - ``os.geteuid``（特权判定）
  - 目录 ``fsync``（Windows 不允许对目录句柄 fsync）
  - ``fcntl``（F_FULLFSYNC）

这里统一给出语义等价的替代：无法等价时降级为无害的空操作，并在调用点保留原有的
路径与符号链接检查（``common.safe``）。特权限定改用 ``IsUserAnAdmin``。
"""
import os
import sys

IS_WINDOWS = os.name == "nt"


def is_admin():
    """当前进程是否有管理员（提升）权限。"""
    if not IS_WINDOWS:
        return hasattr(os, "geteuid") and os.geteuid() == 0
    import ctypes
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def patch_os():
    """幂等地把 POSIX 专有属性补到 ``os`` 上，供既有代码无改动调用。"""
    if not hasattr(os, "O_NOFOLLOW"):
        os.O_NOFOLLOW = 0
    if not hasattr(os, "O_DIRECTORY"):
        os.O_DIRECTORY = 0
    if not hasattr(os, "fchmod"):
        os.fchmod = lambda fd, mode: None          # noqa: ARG005 - POSIX 权限在 Windows 无对应物
    if not hasattr(os, "chown"):
        os.chown = lambda *args, **kwargs: None    # noqa: ARG005
    if not hasattr(os, "geteuid"):
        os.geteuid = lambda: 0 if is_admin() else 1000


def fsync_dir(path):
    """尽力把目录项刷盘；Windows 无法对目录 fsync，直接跳过。"""
    if IS_WINDOWS:
        return
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def full_fsync(fileno):
    """尽量做完全刷盘（macOS 的 F_FULLFSYNC 在其它平台不存在）。"""
    try:
        import fcntl
    except ImportError:
        os.fsync(fileno)
        return
    if hasattr(fcntl, "F_FULLFSYNC"):
        fcntl.fcntl(fileno, fcntl.F_FULLFSYNC)
    else:
        os.fsync(fileno)


def libusb_name():
    return "libusb-1.0.dll" if IS_WINDOWS else "libusb-1.0.dylib"


def describe():
    return {"platform": sys.platform, "windows": IS_WINDOWS, "admin": is_admin(),
            "python": sys.version.split()[0]}


patch_os()
