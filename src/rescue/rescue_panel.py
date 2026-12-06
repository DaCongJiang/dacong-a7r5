"""救砖面板（tkinter Frame）——嵌进 Studio 的"救砖恢复"页签。"""
from __future__ import annotations

import hashlib
import json
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import r5_boot
import rescue_core
import sd_trigger
from serial_com import SerialPort
from usb_fastboot import Fastboot

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def list_com_ports():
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


def removable_drives():
    import ctypes
    import string

    out = []
    try:
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i, letter in enumerate(string.ascii_uppercase):
            if mask & (1 << i):
                root = f"{letter}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(root) == 2:
                    out.append(root)
    except Exception:
        pass
    return out


class RescuePanel(ttk.Frame):
    def __init__(self, parent, log):
        super().__init__(parent, padding=10)
        self.log = log
        self.port = tk.StringVar(value=(list_com_ports() or ["COM1"])[0])
        self.usb1 = tk.StringVar(value="USB 1 (RP2040)：尚未检查")
        self.usb2 = tk.StringVar(value="USB 2 (DATA)：尚未检查")
        self.mode = tk.StringVar(value="相机当前模式：尚未检查")
        self.board_only = tk.BooleanVar(value=True)
        self.pkg_path = tk.StringVar(value="")
        self.parts = tk.StringVar(value="nflasha2")
        self.sectors = tk.StringVar(value="nflasha2=0xa000")
        self.no_backup = tk.BooleanVar(value=False)
        self._backed_up = False
        self._build()

    # ---------- UI ----------
    def _build(self):
        ttk.Label(self, text="救砖恢复（快照引导 / 分区读写 / SD 恢复）",
                  font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w")

        row = ttk.Frame(self)
        row.pack(anchor="w", pady=(8, 4))
        ttk.Label(row, text="RP2040 串口：").pack(side="left")
        self.combo = ttk.Combobox(row, textvariable=self.port, values=list_com_ports(), width=10)
        self.combo.pack(side="left")
        ttk.Button(row, text="刷新", width=6, command=self.refresh_ports).pack(side="left", padx=4)
        ttk.Checkbutton(row, text="仅检查 RP2040", variable=self.board_only).pack(side="left", padx=6)
        ttk.Button(row, text="检查连接", command=self.check).pack(side="left", padx=4)

        for var in (self.usb1, self.usb2, self.mode):
            ttk.Label(self, textvariable=var).pack(anchor="w")

        box = ttk.LabelFrame(self, text="救砖流程（检测 → 备份 → SD 刷写 → 自动重启）", padding=8)
        box.pack(fill="x", pady=8)

        r1 = ttk.Frame(box)
        r1.pack(anchor="w", pady=2)
        ttk.Button(r1, text="① 检测连接（线/RP2040）", command=self.check).pack(side="left")
        ttk.Label(r1, text="确认 RP2040 与相机 fastboot 链路", foreground="#666").pack(side="left", padx=8)

        r2 = ttk.Frame(box)
        r2.pack(anchor="w", pady=2)
        ttk.Button(r2, text="② 备份分区…", command=self.backup_all).pack(side="left")
        ttk.Checkbutton(r2, text="不备份（跳过此步，不推荐）", variable=self.no_backup).pack(side="left", padx=8)

        r3 = ttk.Frame(box)
        r3.pack(anchor="w", pady=2)
        ttk.Button(r3, text="③ 选择固件包", command=self.pick_package).pack(side="left")
        self.pkg_label = ttk.Label(r3, text="（未选择）", foreground="#666")
        self.pkg_label.pack(side="left", padx=8)
        ttk.Button(r3, text="放进存储卡", command=self.copy_to_card).pack(side="left", padx=8)

        r4 = ttk.Frame(box)
        r4.pack(anchor="w", pady=(6, 2))
        ttk.Button(r4, text="④ 写触发位并重启，开始救砖", command=self.flash_and_reboot).pack(side="left")
        ttk.Label(r4, text="写入后相机自动重启，从卡安装固件", foreground="#666").pack(side="left", padx=8)

        bk = ttk.LabelFrame(self, text="备份 / 恢复", padding=8)
        bk.pack(fill="x", pady=4)
        br = ttk.Frame(bk)
        br.pack(anchor="w")
        ttk.Label(br, text="分区：").pack(side="left")
        ttk.Entry(br, textvariable=self.parts, width=40).pack(side="left")
        ttk.Label(br, text=" 扇区：").pack(side="left")
        ttk.Entry(br, textvariable=self.sectors, width=30).pack(side="left")
        br2 = ttk.Frame(bk)
        br2.pack(anchor="w", pady=4)
        ttk.Button(br2, text="备份到目录…", command=self.backup).pack(side="left")
        ttk.Button(br2, text="写回分区…", command=self.restore).pack(side="left", padx=8)

    # ---------- 工具 ----------
    def refresh_ports(self):
        ports = list_com_ports()
        self.combo["values"] = ports
        if ports and self.port.get() not in ports:
            self.port.set(ports[0])
        self.log("检测到串口：" + (", ".join(ports) if ports else "无"))

    def _bg(self, fn):
        def run():
            try:
                fn()
            except Exception as exc:
                self.log(f"错误：{exc}")

        threading.Thread(target=run, daemon=True).start()

    # ---------- 检查 ----------
    def check(self):
        self._bg(self._check)

    def _check(self):
        port = self.port.get().strip()
        self.log(f"打开 {port}…")
        bridge = r5_boot.Bridge(port)
        try:
            ver = bridge.command(1)
            self.log(f"RP2040 握手成功（{ver.decode('latin1')}）")
            if not ver.strip().startswith(b"uart_boot 1"):
                self.log("固件版本不匹配：必须是 uart_boot 1（v2 协议不兼容，会一直无响应）")
                self.log("请刷 assets/uart_boot_v1.ino.uf2（见 RESCUE-RUNBOOK.md 第 2 节）")
                self.usb1.set("USB 1 (RP2040)：固件版本不匹配")
                return
            records = r5_boot.boot_records((ASSETS / "fastboot.bin").read_bytes())
            self.log(f"引导记录 {len(records)} 条（摘要已校验）")
            if self.board_only.get():
                self.usb1.set("USB 1 (RP2040)：已验证")
                self.usb2.set("USB 2 (DATA)：未检查（仅板级）")
                self.mode.set("相机当前模式：未检查")
                self.log("仅板级自检通过")
                return
            with open("uart.bin", "wb") as log:
                r5_boot.start_ram(bridge, records, log)
            self.usb1.set("USB 1 (RP2040)：已验证，已进恢复模式")
        finally:
            bridge.close()
        try:
            fb = Fastboot()
        except Exception as exc:
            self.usb2.set("USB 2 (DATA)：未检测到相机")
            self.log(f"fastboot 未出现：{exc}")
            return
        try:
            self.usb2.set("USB 2 (DATA)：已连接")
            self.log("version: " + fb.getvar("version"))
            fb.command("oem partition")
            self.mode.set("相机当前模式：恢复模式（fastboot）")
        finally:
            fb.close()

    # ---------- SD ----------
    def pick_package(self):
        default = Path(r"D:\A7R5\rollback\BODYDATA-4.48-as-4.60.DAT")
        if default.exists() and messagebox.askyesno("现成包", f"使用回滚包？\n{default}"):
            self.pkg_path.set(str(default))
            self.pkg_label.configure(text=default.name)
            return
        path = filedialog.askopenfilename(title="选择 BODYDATA.DAT",
                                         filetypes=[("DAT", "*.DAT"), ("所有文件", "*.*")])
        if path:
            self.pkg_path.set(path)
            self.pkg_label.configure(text=Path(path).name)

    def copy_to_card(self):
        src = Path(self.pkg_path.get()) if self.pkg_path.get() else None
        if src is None or not src.exists():
            messagebox.showerror("错误", "请先选固件包（①）")
            return
        drives = removable_drives()
        if not drives:
            messagebox.showerror("错误", "没有检测到可移动磁盘")
            return
        dst = Path(drives[0]) / "BODYDATA.DAT"
        if dst.exists() and not messagebox.askyesno("覆盖", f"{dst} 已存在，覆盖？"):
            return
        self.log(f"复制到 {dst} …")
        shutil.copyfile(src, dst)

        def sha(p):
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for b in iter(lambda: f.read(4 << 20), b""):
                    h.update(b)
            return h.hexdigest()

        ok = sha(src) == sha(dst)
        self.log("完成，哈希一致" if ok else "哈希不一致！")
        messagebox.showinfo("完成" if ok else "失败", str(dst))

    # ---------- 救砖流程：检测 → 备份 → SD → 重启 ----------
    def backup_all(self):
        if self._backed_up and not messagebox.askyesno("再次备份", "本次会话已备份过一次，再备份一份？"):
            return
        out = filedialog.askdirectory(title="备份输出目录")
        if not out:
            return
        self._bg(lambda: self._backup(Path(out)))

    def flash_and_reboot(self):
        if not self.no_backup.get() and not self._backed_up:
            if not messagebox.askyesno(
                "尚未备份",
                "还没有备份分区。\n\n变砖风险由刷写造成，建议先点「② 备份分区…」。\n\n仍要继续（跳过备份）吗？",
                icon="warning",
            ):
                return
        if not messagebox.askyesno(
            "开始救砖",
            "流程：检查固件 → 进 fastboot → 写触发位 → 校验 → 自动重启相机开始从卡更新。\n"
            "（请先把 BODYDATA.DAT 放入卡的 SLOT1）继续？",
        ):
            return
        self._bg(self._flash_and_reboot)

    def _flash_and_reboot(self):
        port = self.port.get().strip()
        bridge = r5_boot.Bridge(port)
        try:
            ver = bridge.command(1)
            self.log(f"RP2040：{ver.decode('latin1')}")
            if not ver.strip().startswith(b"uart_boot 1"):
                self.log("固件版本不匹配：必须 uart_boot 1，请先刷 v1 UF2")
                return
            records = r5_boot.boot_records((ASSETS / "fastboot.bin").read_bytes())
            self.log("引导记录 " + str(len(records)) + " 条")
            with open("uart.bin", "wb") as log:
                r5_boot.start_ram(bridge, records, log)
        finally:
            bridge.close()

        fb = Fastboot()
        try:
            self.log("fastboot 已连接，version " + fb.getvar("version"))
            res = rescue_core.write_trigger(fb, log=self.log)
            if not res["ok"]:
                self.log("触发位写入失败")
                return
            self.log("触发位写入并校验成功")
            self._card_check()
            self.log("发送重启，相机将从卡启动更新…")
            try:
                fb.command("reboot")
            except Exception as exc:
                self.log("reboot 发送失败，请手动重启相机：" + str(exc))
        finally:
            fb.close()
        self.log("已重启；等待相机从卡安装更新（单闪 → 三闪 → 五闪）")

    def _card_check(self):
        import ctypes

        drives = removable_drives()
        if not drives:
            self.log("提示：未检测到 SD 卡（读卡器），请确认卡已插入相机")
            return
        root = drives[0] + "\\"
        buf = ctypes.create_unicode_buffer(64)
        ctypes.windll.kernel32.GetVolumeInformationW(ctypes.c_wchar_p(root), None, 0, None, None, None, buf, 64)
        fs = buf.value
        self.log(f"检测到可移动盘 {drives[0]}，文件系统：{fs}")
        if fs.upper() == "NTFS":
            self.log("警告：NTFS 相机不认！请格式化为 exFAT 或 FAT32")
            return
        p = Path(drives[0]) / "BODYDATA.DAT"
        if not p.exists():
            self.log(f"警告：{p} 不存在，更新器会报闪灯错误")
            return
        self.log(f"BODYDATA.DAT 存在，{p.stat().st_size} 字节")

    def write_trigger(self):
        if not messagebox.askyesno("确认", "会改写 nflasha2 的 dat4 并补 mode/mode5，继续？"):
            return
        self._bg(self._write_trigger)

    def _write_trigger(self):
        fb = Fastboot()
        try:
            res = rescue_core.write_trigger(fb, log=self.log)
            self.log("触发位写入成功" if res["ok"] else "触发位写入失败（回读不一致）")
        finally:
            fb.close()

    # ---------- 备份 / 恢复 ----------
    def _secs(self):
        d = {}
        for item in self.sectors.get().split():
            k, _, v = item.partition("=")
            d[k] = int(v, 0)
        return d

    def backup(self):
        out = filedialog.askdirectory(title="备份输出目录")
        if not out:
            return
        self._bg(lambda: self._backup(Path(out)))

    def _backup(self, out: Path):
        secs = self._secs()
        fb = Fastboot()
        manifest = {}
        try:
            for name in self.parts.get().split():
                if name not in secs:
                    self.log(f"跳过 {name}：未提供扇区数")
                    continue
                self.log(f"读 {name} …")
                t = out / f"{name}.logical.bin"
                fb.upload(f"oem partition dump {name} 0 {secs[name]:#x}", t)
                h = hashlib.sha256(t.read_bytes()).hexdigest()
                manifest[name] = {"file": t.name, "bytes": t.stat().st_size, "sha256": h}
                self.log(f"  {name}: {t.stat().st_size} B  sha256={h}")
        finally:
            fb.close()
        if manifest:
            (out / "backup-manifest.json").write_text(
                json.dumps({"partitions": manifest}, ensure_ascii=False, indent=2), encoding="utf-8")
            self._backed_up = True
            self.log("备份完成，清单已写入 backup-manifest.json")

    def restore(self):
        path = filedialog.askopenfilename(title="选择分区备份")
        if not path or not messagebox.askyesno("确认", "写回会覆盖相机分区，继续？"):
            return
        name = Path(path).name.split(".")[0]
        secs = self._secs()
        self._bg(lambda: self._restore(path, name, secs[name]))

    def _restore(self, path, name, sectors):
        data = Path(path).read_bytes()
        fb = Fastboot()
        try:
            fb.flash(name, data)
            t = Path(path + ".readback.bin")
            fb.upload(f"oem partition dump {name} 0 {sectors:#x}", t)
            self.log("回读一致" if t.read_bytes() == data else "回读不一致！")
        finally:
            fb.close()
