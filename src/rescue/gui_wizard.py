"""A7R5 救砖工具 —— 图形向导（tkinter）。

对标卖家 UI 的五步：准备转接头 → 检查连接 → 从 SD 卡恢复 → 备份相机 → 恢复已保存状态。
"""
from __future__ import annotations

import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def list_com_ports():
    """从注册表读取当前存在的串口（不依赖 pyserial）。"""
    ports = []
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            i = 0
            while True:
                try:
                    _, value, _ = winreg.EnumValue(key, i)
                except OSError:
                    break
                if value not in ports:
                    ports.append(value)
                i += 1
    except Exception:
        pass
    return sorted(ports)



ASSETS = APP / "assets"


def removable_drives():
    """返回可移动磁盘根路径列表，如 ['E:\\']。"""
    import ctypes
    import string

    drives = []
    try:
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i, letter in enumerate(string.ascii_uppercase):
            if not mask & (1 << i):
                continue
            root = f"{letter}:\\"
            if ctypes.windll.kernel32.GetDriveTypeW(root) == 2:  # DRIVE_REMOVABLE
                drives.append(root)
    except Exception:
        pass
    return drives


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("A7R5 救砖工具")
        root.geometry("1120x900")
        self.logq: queue.Queue[str] = queue.Queue()
        self.port = tk.StringVar(value="COM5")
        self.usb1 = tk.StringVar(value="USB 1 (RP2040)：尚未检查")
        self.usb2 = tk.StringVar(value="USB 2 (DATA)：尚未检查")
        self.mode = tk.StringVar(value="相机当前模式：尚未检查")
        self.pkg_path = tk.StringVar(value="")
        self._build()
        ports = list_com_ports()
        if ports:
            self.port.set(ports[0])
        self._drain()

    # ---------- UI ----------
    def _build(self):
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=8, pady=8)

        # ---------- ① 准备：接线图 ----------
        t1 = ttk.Frame(nb)
        nb.add(t1, text="① 准备转接头")
        ttk.Label(t1, text="照着这张图接 8 根线（点“显示固件位置”拿 UF2）",
                  font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        # 优先用预缩放的清晰图（LANCZOS），避免 subsample 的锯齿
        img_path = self.assets_dir() / "wiring_app.png"
        if not img_path.exists():
            img_path = self.assets_dir() / "wiring.png"
        self.wiring_img = None
        if img_path.exists():
            try:
                self.wiring_img = tk.PhotoImage(file=str(img_path))
                if self.wiring_img.width() > 1400:  # 实在太大才降采样
                    f = 2
                    self.wiring_img = self.wiring_img.subsample(f, f)
                ttk.Label(t1, image=self.wiring_img).pack(anchor="w", padx=10, pady=4)
            except Exception:
                self.wiring_img = None
        if self.wiring_img is None:
            ttk.Label(t1, text="（接线图 assets/wiring.png 未找到）").pack(anchor="w", padx=10)
        rowb = ttk.Frame(t1)
        rowb.pack(anchor="w", padx=10, pady=(6, 0))
        ttk.Button(rowb, text="显示固件位置", command=self._open_assets).pack(side="left")
        ttk.Button(rowb, text="查看原图", command=self._open_wiring).pack(side="left", padx=8)
        self.path_label = ttk.Label(t1, foreground="#666", text="")
        self.path_label.pack(anchor="w", padx=10)
        try:
            self.path_label.configure(text="固件文件夹：" + str(self.assets_dir()))
        except Exception:
            pass

        # ---------- ② 检查连接 ----------
        t2 = ttk.Frame(nb)
        nb.add(t2, text="② 检查连接")
        row = ttk.Frame(t2)
        row.pack(anchor="w", padx=12, pady=(14, 6))
        ttk.Label(row, text="RP2040 串口：").pack(side="left")
        self.combo2 = ttk.Combobox(row, textvariable=self.port, values=list_com_ports(), width=10)
        self.combo2.pack(side="left")
        ttk.Button(row, text="刷新", width=6, command=self._refresh_ports).pack(side="left", padx=4)
        self.board_only = tk.BooleanVar(value=True)
        ttk.Checkbutton(row, text="仅检查 RP2040（不接相机）", variable=self.board_only).pack(side="left", padx=10)
        ttk.Button(row, text="开始检查", command=self.check).pack(side="left", padx=6)

        ttk.Label(t2, justify="left", text=(
            "检查流程：打开串口 → 握手（uart_boot）→ 复位相机 → 发 64 条引导记录 → "
            "等 [mira] fastboot ready → 找 USB 18d1:4ee0 → 读版本与分区表。"
        )).pack(anchor="w", padx=12, pady=(4, 8))

        for var in (self.usb1, self.usb2, self.mode):
            ttk.Label(t2, textvariable=var, font=("Microsoft YaHei UI", 10)).pack(anchor="w", padx=12, pady=2)

        # ---------- ③ 从 SD 卡恢复 ----------
        t3 = ttk.Frame(nb)
        nb.add(t3, text="③ 从 SD 卡恢复")
        ttk.Label(t3, text="按顺序三步：① 选固件包 → ③ 放进卡 → ② 写触发位",
                  font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", padx=12, pady=(12, 6))

        row1 = ttk.Frame(t3)
        row1.pack(anchor="w", padx=12, pady=2)
        ttk.Button(row1, text="① 帮我下载/选择固件包", command=self.pick_package).pack(side="left")
        self.pkg_label = ttk.Label(row1, text="（未选择）", foreground="#555")
        self.pkg_label.pack(side="left", padx=8)

        row3 = ttk.Frame(t3)
        row3.pack(anchor="w", padx=12, pady=2)
        ttk.Button(row3, text="③ 帮我放进存储卡", command=self.copy_to_card).pack(side="left")
        ttk.Label(row3, foreground="#555", text="（自动改名为 BODYDATA.DAT 并校验哈希）").pack(side="left", padx=8)

        row2 = ttk.Frame(t3)
        row2.pack(anchor="w", padx=12, pady=2)
        ttk.Button(row2, text="② 我已放入相机卡 1，写触发位", command=self.sd).pack(side="left")

        ttk.Label(t3, justify="left", text=(
            "\n说明：③ 把固件包写进 SD 卡根目录；② 让相机进入恢复模式并写 nflasha2 触发位\n"
            "（dat4=0x0000 + mode/mode5），相机下次启动会用自带更新器安装卡上的包（可降级）。"
        )).pack(anchor="w", padx=12, pady=(8, 0))

        # ---------- ④ 备份 ----------
        t4 = ttk.Frame(nb)
        nb.add(t4, text="④ 备份相机")
        ttk.Label(t4, text="分区（空格分隔）：").pack(anchor="w", padx=12, pady=(12, 0))
        self.parts = tk.StringVar(value="nflasha15 nflasha8 nflasha3")
        ttk.Entry(t4, textvariable=self.parts, width=60).pack(anchor="w", padx=12)
        ttk.Label(t4, text="扇区数（name=hex，空格分隔）：").pack(anchor="w", padx=12, pady=(8, 0))
        self.sectors = tk.StringVar(value="nflasha15=0x31200 nflasha8=0x2d00 nflasha3=0x3ca0")
        ttk.Entry(t4, textvariable=self.sectors, width=60).pack(anchor="w", padx=12)
        ttk.Button(t4, text="选择输出目录并备份", command=self.backup).pack(anchor="w", padx=12, pady=10)

        # ---------- ⑤ 恢复 ----------
        t5 = ttk.Frame(nb)
        nb.add(t5, text="⑤ 恢复已保存状态")
        tk.Label(t5, text="把一个分区的备份文件写回相机（危险，需确认）。").pack(anchor="w", padx=12, pady=12)
        ttk.Button(t5, text="选择文件并写回…", command=self.restore).pack(anchor="w", padx=12)

        # ---------- ⑥ 打包 / 通用密钥 ----------
        t6 = ttk.Frame(nb)
        nb.add(t6, text="⑥ 打包 / 密钥")
        ttk.Label(t6, text="A7R5 Studio 工作台（打包固件 / 刷写通用密钥）",
                  font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", padx=12, pady=(12, 4))
        ttk.Label(t6, justify="left", text=(
            "Studio 负责：选参数 → 生成并签名 DAT（可任意改版本号）；\n"
            "以及：相机正常开机时通过 USB 服务模式刷写通用密钥（信任环境）。\n\n"
            "两者互补：密钥让相机接受研究钥匙签名的包；\n"
            "固件刷坏变砖时，用 ②③④⑤ 的救砖流程救回来。"
        )).pack(anchor="w", padx=12, pady=(0, 8))
        row6 = ttk.Frame(t6)
        row6.pack(anchor="w", padx=12, pady=4)
        ttk.Button(row6, text="打开 Studio 打包 / 密钥页", command=self.open_studio).pack(side="left")
        self.studio_label = ttk.Label(row6, text="", foreground="#555")
        self.studio_label.pack(side="left", padx=8)
        try:
            import studio_link

            base = studio_link.find_studio()
            self.studio_label.configure(text=("已找到：" + str(base)) if base else "未找到 Studio（请确认安装路径）")
        except Exception as exc:
            self.studio_label.configure(text=f"Studio 模块异常：{exc}")

        # ---------- 日志 ----------
        frm = ttk.Frame(self.root)
        frm.pack(fill="both", expand=False, padx=8, pady=(0, 8))
        self.text = tk.Text(frm, height=12, wrap="word")
        self.text.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(frm, command=self.text.yview)
        sb.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=sb.set)

    def _refresh_ports(self):
        ports = list_com_ports()
        for combo in (getattr(self, "combo1", None), getattr(self, "combo2", None)):
            if combo is not None:
                combo["values"] = ports
        if ports and self.port.get() not in ports:
            self.port.set(ports[0])
        self.log("检测到串口：" + (", ".join(ports) if ports else "无（检查 USB 线/驱动）"))

    def assets_dir(self) -> Path:
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
        target = base / "assets"
        return target if target.exists() else ASSETS

    def _open_wiring(self):
        import subprocess

        target = self.assets_dir() / "wiring.png"
        try:
            subprocess.Popen(["explorer.exe", str(target)])
        except Exception:
            messagebox.showinfo("接线图位置", f"原图：\n{target}")

    def _open_assets(self):
        import subprocess

        target = self.assets_dir()
        uf2 = target / "uart_boot.ino.uf2"
        try:
            subprocess.Popen(["explorer.exe", str(target)])
            self.log(f"已打开：{target}")
        except Exception:
            self.log(f"打不开资源管理器，路径：{target}")
        messagebox.showinfo(
            "固件位置",
            f"RP2040 固件：\n{uf2}\n\n"
            f"文件夹：\n{target}\n\n"
            "烧录：按住 BOOTSEL 插 USB → 出现 RPI-RP2 盘 → 把 uart_boot.ino.uf2 拖进去。",
        )

    def log(self, msg: str):
        self.logq.put(msg)

    def _drain(self):
        try:
            while True:
                self.text.insert("end", self.logq.get_nowait() + "\n")
                self.text.see("end")
        except queue.Empty:
            pass
        self.root.after(100, self._drain)

    def _run_bg(self, fn):
        def wrapper():
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                self.log(f"错误：{exc}")
        threading.Thread(target=wrapper, daemon=True).start()

    # ---------- 操作 ----------
    def check(self):
        self._run_bg(self._check)

    def _check(self):
        import r5_boot
        from usb_fastboot import Fastboot

        port = self.port.get().strip()
        self.log(f"打开 {port}…")
        bridge = r5_boot.Bridge(port)
        self.usb1.set("USB 1 (RP2040)：已打开")
        try:
            ver = bridge.command(1)
        except Exception as exc:
            self.log(f"握手失败：{exc}")
            self.log("提示：握手不需要相机。请检查：① 板子刷的是 uart_boot.ino.uf2 吗；② 选中的是不是 RP2040 的串口（不是 ESP32/CH340）；③ 换板子另一个 USB-C 口再刷新试试。")
            self.usb1.set("USB 1 (RP2040)：无应答（固件/端口问题）")
            bridge.close()
            return
        if not ver.strip().startswith(b"uart_boot 1"):
            self.log(f"固件版本不符：{ver!r}（必须 b'uart_boot 1'；v2 协议不兼容）")
            self.log("请刷 assets/uart_boot_v1.uf2（构建方法见 RESCUE-RUNBOOK.md 第 2 节）")
            self.usb1.set("USB 1 (RP2040)：固件版本不匹配（需 v1）")
            bridge.close()
            return
        self.log(f"RP2040 握手成功（{ver.decode('latin1')}）")
        payload_check = r5_boot.boot_records((ASSETS / "fastboot.bin").read_bytes())
        self.log(f"引导记录生成正常（{len(payload_check)} 条，摘要校验通过）")
        if getattr(self, "board_only", None) is not None and self.board_only.get():
            self.usb1.set("USB 1 (RP2040)：已验证（握手 + 记录生成）")
            self.usb2.set("USB 2 (DATA)：未检查（仅板级自检）")
            self.mode.set("相机当前模式：未检查（需要 Multi 线）")
            self.log("仅板级自检完成：板子、固件、串口链路都正常；接上 Multi 线后可取消勾选做整机检查。")
            bridge.close()
            return
        try:
            payload = (ASSETS / "fastboot.bin").read_bytes()
            records = r5_boot.boot_records(payload)
            self.log(f"载荷 {len(payload)} B，引导记录 {len(records)} 条（摘要已校验）")
            with open(Path("uart.bin"), "wb") as log:
                r5_boot.start_ram(bridge, records, log)
        finally:
            bridge.close()
        self.usb1.set("USB 1 (RP2040)：已验证，已进入临时恢复模式")
        self.log("RAM 引导完成，检查 fastboot…")
        try:
            f = Fastboot()
        except Exception as exc:
            self.usb2.set("USB 2 (DATA)：未检测到相机（检查 Multi 线/相机开机）")
            self.mode.set("相机当前模式：未知（fastboot 未出现）")
            self.log(f"未发现 fastboot 设备：{exc}")
            self.log("提示：这一步需要 Multi 线接相机并开机；没有线时请勾选“仅检查 RP2040”。")
            return
        try:
            self.usb2.set("USB 2 (DATA)：已连接")
            self.log("version: " + f.getvar("version"))
            f.command("oem partition")
            self.mode.set("相机当前模式：临时恢复模式（fastboot）")
        finally:
            f.close()

    def backup(self):
        self._run_bg(self._backup)

    def _backup(self):
        from usb_fastboot import Fastboot

        out = filedialog.askdirectory(title="选择备份输出目录")
        if not out:
            return
        secs = {}
        for item in self.sectors.get().split():
            k, _, v = item.partition("=")
            secs[k] = int(v, 0)
        outdir = Path(out) / time.strftime("backup-%Y%m%d-%H%M%S")
        outdir.mkdir(parents=True)
        f = Fastboot()
        try:
            for name in self.parts.get().split():
                self.log(f"读取 {name}（{secs[name]:#x} 扇区）…")
                t = outdir / f"{name}.logical.bin"
                f.upload(f"oem partition dump {name} 0 {secs[name]:#x}", t)
                self.log(f"  {name}: {t.stat().st_size} B")
        finally:
            f.close()
        self.log(f"备份完成：{outdir}")


    def open_studio(self):
        try:
            import studio_link

            base = studio_link.launch()
            self.log(f"已启动 Studio：{base}")
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))

    def pick_package(self):
        from tkinter import filedialog

        default = Path(r"D:\A7R5\rollback\BODYDATA-4.48-as-4.60.DAT")
        if self.pkg_path.get() == "" and default.exists():
            if messagebox.askyesno("使用现成包", f"检测到回滚包：\n{default}\n\n直接使用它吗？"):
                self.pkg_path.set(str(default))
                self.pkg_label.configure(text=default.name)
                self.log(f"固件包：{default}")
                return
        path = filedialog.askopenfilename(title="选择 BODYDATA.DAT", filetypes=[("DAT", "*.DAT"), ("所有文件", "*.*")])
        if path:
            self.pkg_path.set(path)
            self.pkg_label.configure(text=Path(path).name)
            self.log(f"固件包：{path}")

    def copy_to_card(self):
        import hashlib
        import shutil

        src = Path(self.pkg_path.get()) if self.pkg_path.get() else None
        if src is None or not src.exists():
            messagebox.showerror("错误", "请先选固件包（①）")
            return
        drives = removable_drives()
        if not drives:
            messagebox.showerror("错误", "没有检测到可移动磁盘（SD 卡）")
            return
        target = drives[0]
        if len(drives) > 1:
            from tkinter import simpledialog

            choice = simpledialog.askstring("选择磁盘", "检测到多个可移动磁盘，请输入盘符（如 E:）：\n" + ", ".join(drives))
            if not choice:
                return
            target = choice.strip().rstrip("\\") + "\\"
        dst = Path(target) / "BODYDATA.DAT"
        if dst.exists() and not messagebox.askyesno("覆盖", f"{dst} 已存在，覆盖吗？"):
            return
        self.log(f"复制到 {dst} …")
        shutil.copyfile(src, dst)

        def sha(p):
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for b in iter(lambda: f.read(4 << 20), b""):
                    h.update(b)
            return h.hexdigest()

        if sha(src) != sha(dst):
            messagebox.showerror("校验失败", "复制后哈希不一致，请重试")
            return
        self.log(f"完成：{dst}（{dst.stat().st_size} B，哈希一致）")
        messagebox.showinfo("完成", f"已放入：\n{dst}")

    def sd(self):
        if not messagebox.askyesno("确认", "会把 nflasha2 里的 /updater/dat4 改成 0.00 并写回，继续？"):
            return
        self._run_bg(self._sd)

    def _sd(self):
        import rescue_core
        from usb_fastboot import Fastboot

        f = Fastboot()
        try:
            self.log("读取 nflasha2（20 MiB）→ FAT12 修补 → 写入 → 回读…")
            res = rescue_core.write_trigger(f, log=self.log)
            if res.get("ok"):
                self.log("触发位写入并校验成功（共 %d 轮）" % res.get("rounds", 1))
                self.log("请把 BODYDATA.DAT 放到 SLOT1，重启相机，等待原厂更新器安装")
            else:
                self.log("触发位写入失败：多次回读仍不一致")
        finally:
            f.close()

    def restore(self):
        if not messagebox.askyesno("确认", "写回分区会覆盖相机内容，确定继续？"):
            return
        path = filedialog.askopenfilename(title="选择分区备份文件")
        if not path:
            return
        name = path.split("\\")[-1].split(".")[0]
        secs = {}
        for item in self.sectors.get().split():
            k, _, v = item.partition("=")
            secs[k] = int(v, 0)
        if name not in secs:
            messagebox.showerror("错误", f"请先在④里填写 {name} 的扇区数")
            return
        self._run_bg(lambda: self._restore(path, name, secs[name]))

    def _restore(self, path, name, sectors):
        from usb_fastboot import Fastboot

        data = Path(path).read_bytes()
        self.log(f"写回 {name}：{len(data)} B")
        f = Fastboot()
        try:
            f.flash(name, data)
            t = Path(path + ".readback.bin")
            f.upload(f"oem partition dump {name} 0 {sectors:#x}", t)
            same = t.read_bytes() == data
            self.log("回读一致" if same else "回读不一致！")
        finally:
            f.close()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
