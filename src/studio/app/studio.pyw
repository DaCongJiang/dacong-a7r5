#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A7R5 Studio — Windows 客户端。

界面只负责选择参数、发起固定动作和展示回执；所有设备与固件逻辑都在
engine/ 里以独立进程运行（bootstrap.py），界面不直接触碰 USB 或相机文件。
"""
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP = Path(__file__).resolve().parent
ROOT = APP.parent
ENGINE = ROOT / "engine"
PYTHON = ENGINE / "python" / "python.exe"
BOOTSTRAP = ENGINE / "bootstrap.py"
OFFICIAL_SHA = "51e1176a255a9a4b4782dfbcfa6c5f332b71173bdfe9ed2bcf4fca6bcbc6c2e2"
TASKS = ROOT / "tasks"

FEATURES = [
    ("fl23", "FL2 / FL3 菜单（原厂组开放选择器）"),
    ("looks", "六款自定义外观（Classic Neg. 等）"),
    ("ntsc", "关闭 NTSC 提示（保留 PAL / 帧率选项）"),
    ("sound", "电子快门声音（R5S 音频导入）"),
]

RISK = """\
使用前请完整阅读：

1. 本项目为个人非商业研究用途。它修改的是相机更新器的信任策略，
   不是官方功能，也不解除 BootROM 或其它处理器的安全启动。
2. 安装信任环境会写入相机更新器分区的 258 个扇区（132,096 字节）。
   写入不是原子操作：断电、拔线或硬件故障都可能导致更新器损坏，
   相机可能无法再进入拍摄系统。没有自动回滚。
3. 安装完成后，相机只接受用本工具附带的研究身份签名的更新包。
   官方更新包将不再被接纳，除非恢复原厂更新器。
4. 固件包只能通过 SD 卡 / CFexpress Type A 卡由机身菜单刷写。
   机身是否接纳某个版本号仍由相机自己的准入规则决定，本工具不保证。
5. 本 Windows 客户端的固件构建路径与 macOS 版同源并已离线校验；
   USB 安装路径为 Windows 平台移植实现，尚未在实机验收。
   请先运行「设备自检」，确认驱动与接口指纹全部匹配后再执行写入。
6. 免责声明：本软件按“现状”提供，不附带任何明示或暗示的担保。
   作者不对因使用本软件造成的设备损坏、数据丢失、保修失效或任何
   直接/间接损失承担责任。使用即表示你已理解并自愿承担全部风险。
7. 请遵守当地法律法规与索尼的最终用户许可协议；本软件仅供个人研究，
   禁止商业用途与二次售卖。
"""


def admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_elevated():
    import ctypes
    script = str(Path(__file__).resolve())
    params = f'"{script}"'
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(PYTHON), params, str(ROOT), 1)
    return rc > 32


def sha256_file(path, on_progress=None):
    import hashlib
    h = hashlib.sha256()
    size = os.path.getsize(path)
    done = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            done += len(chunk)
            if on_progress and size:
                on_progress(done / size)
    return h.hexdigest()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("A7R5 Studio")
        self.geometry("980x760")
        self.minsize(900, 680)
        self.events = queue.Queue()
        self.proc = None
        self.busy = False
        self.last_probe = None
        self._build_style()
        self._build_ui()
        self.after(80, self._pump)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        try:
            self._icon = tk.PhotoImage(file=str(APP / "icon.png"))
            self.iconphoto(True, self._icon)
        except Exception:
            self._icon = None
        self._refresh_admin()

    # ------------------------------------------------------------------ style
    def _build_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 15, "bold"))
        style.configure("Hint.TLabel", foreground="#555555")
        style.configure("Ok.TLabel", foreground="#146c2e")
        style.configure("Warn.TLabel", foreground="#a35200")
        style.configure("Bad.TLabel", foreground="#a80000")
        style.configure("Go.TButton", font=("Microsoft YaHei UI", 10, "bold"))

    # --------------------------------------------------------------------- ui
    def _build_ui(self):
        head = ttk.Frame(self, padding=(16, 12, 16, 4))
        head.pack(fill="x")
        ttk.Label(head, text="A7R5 Studio", style="Title.TLabel").pack(side="left")
        ttk.Label(head, text="ILCE-7RM5 · Windows 客户端", style="Hint.TLabel").pack(side="left", padx=12)
        self.admin_label = ttk.Label(head, text="", style="Warn.TLabel")
        self.admin_label.pack(side="right")
        self.admin_button = ttk.Button(head, text="以管理员身份重启", command=self._elevate)
        self.admin_button.pack(side="right", padx=8)

        # 底部状态区先固定在窗口下沿，保证「清空日志 / 进度条」不会被标签页挤掉。
        bottom = ttk.Frame(self, padding=(16, 0, 16, 12))
        bottom.pack(side="bottom", fill="both", expand=False)
        self.bottom = bottom

        nb = ttk.Notebook(self)
        nb.pack(side="top", fill="both", expand=True, padx=16, pady=8)
        self.nb = nb
        nb.add(self._tab_firmware(nb), text="  固件工坊  ")
        nb.add(self._tab_device(nb), text="  设备维护  ")
        nb.add(self._tab_rescue(nb), text="  救砖恢复  ")
        nb.add(self._tab_help(nb), text="  使用说明  ")

        bar = ttk.Frame(bottom)
        bar.pack(fill="x")
        self.status = ttk.Label(bar, text="就绪", style="Hint.TLabel")
        self.status.pack(side="left")
        ttk.Button(bar, text="清空日志", command=self._clear_log).pack(side="right")
        self.progress = ttk.Progressbar(bar, mode="determinate", length=220)
        self.progress.pack(side="right", padx=10)

        logf = ttk.Frame(bottom)
        logf.pack(fill="both", expand=True, pady=(6, 0))
        self.log = tk.Text(logf, height=10, wrap="word", font=("Consolas", 9),
                           background="#111418", foreground="#d6d9dd", insertbackground="#d6d9dd")
        sb = ttk.Scrollbar(logf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.log.tag_config("err", foreground="#ff8a80")
        self.log.tag_config("ok", foreground="#8ee08e")
        self.log.tag_config("warn", foreground="#ffcc80")
        self.log.tag_config("dim", foreground="#8b949e")

    def _tab_firmware(self, parent):
        f = ttk.Frame(parent, padding=16)

        ttk.Label(f, text="1  选择官方原包",
                  style="Title.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text="必须是 ILCE-7RM5 官方 4.00 的 BODYDATA.DAT（754,525,608 字节）",
                  style="Hint.TLabel").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 6))
        self.src_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.src_var, width=78).grid(row=2, column=0, columnspan=2, sticky="we")
        ttk.Button(f, text="选择…", command=self._pick_source).grid(row=2, column=2, padx=(8, 0))
        self.src_state = ttk.Label(f, text="未校验", style="Hint.TLabel")
        self.src_state.grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 14))

        ttk.Label(f, text="2  选择功能", style="Title.TLabel").grid(row=4, column=0, columnspan=3, sticky="w")
        self.feature_vars = {}
        for index, (key, text) in enumerate(FEATURES):
            var = tk.BooleanVar(value=True)
            self.feature_vars[key] = var
            ttk.Checkbutton(f, text=text, variable=var).grid(
                row=5 + index, column=0, columnspan=3, sticky="w", pady=1)

        row = 5 + len(FEATURES) + 1
        ttk.Label(f, text="3  输出", style="Title.TLabel").grid(row=row, column=0, columnspan=3, sticky="w", pady=(14, 0))
        self.out_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.out_var, width=78).grid(row=row + 1, column=0, columnspan=2, sticky="we", pady=4)
        ttk.Button(f, text="另存为…", command=self._pick_output).grid(row=row + 1, column=2, padx=(8, 0))

        line = ttk.Frame(f)
        line.grid(row=row + 2, column=0, columnspan=3, sticky="w", pady=6)
        ttk.Label(line, text="发布版本号").pack(side="left")
        self.version_var = tk.StringVar(value="4.06")
        ttk.Entry(line, textvariable=self.version_var, width=8).pack(side="left", padx=8)
        ttk.Label(line, text="只改容器版本标识，不改变内容来源；请自行确认机身准入",
                  style="Hint.TLabel").pack(side="left")

        self.build_button = ttk.Button(f, text="开始构建固件包", style="Go.TButton", command=self._build_firmware)
        self.build_button.grid(row=row + 3, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.fw_state = ttk.Label(f, text="", style="Hint.TLabel")
        self.fw_state.grid(row=row + 3, column=2, sticky="e")

        f.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        return f

    def _tab_device(self, parent):
        f = ttk.Frame(parent, padding=16)
        ttk.Label(f, text="设备维护", style="Title.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(f,
                  text="前提：相机开机 → 数据线连接 → 机身上选择「海量存储器 / MSC」。\n"
                       "Windows 需要先用 WinUSB 绑定该相机的两个身份（普通 0e0a 与服务 0336），\n"
                       "否则无法声明 USB 接口。绑定后相机不再作为磁盘出现，这是预期行为。",
                  style="Hint.TLabel", justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 12))

        box = ttk.LabelFrame(f, text=" 第 1 步：驱动准备 ")
        box.grid(row=2, column=0, columnspan=2, sticky="we", pady=4)
        ttk.Label(box, text="用 Zadig 为 USB\\VID_054C&PID_0E0A 和 PID_0336 安装 WinUSB 驱动。",
                  justify="left").pack(anchor="w", padx=10, pady=(8, 2))
        ttk.Label(box, text="Zadig 不在本包内分发；请从官方发布页取得后自行确认来源。",
                  style="Hint.TLabel").pack(anchor="w", padx=10, pady=(0, 8))

        box2 = ttk.LabelFrame(f, text=" 第 2 步：设备自检（只读，安全） ")
        box2.grid(row=3, column=0, columnspan=2, sticky="we", pady=4)
        self.probe_button = ttk.Button(box2, text="运行设备自检", command=self._probe)
        self.probe_button.pack(anchor="w", padx=10, pady=8)
        self.probe_text = tk.Text(box2, height=9, wrap="word", font=("Consolas", 9),
                                  background="#f4f5f7", relief="flat")
        self.probe_text.pack(fill="x", padx=10, pady=(0, 10))
        self.probe_text.configure(state="disabled")

        box3 = ttk.LabelFrame(f, text=" 第 3 步：写入 ")
        box3.grid(row=4, column=0, columnspan=2, sticky="we", pady=4)
        btnrow = ttk.Frame(box3)
        btnrow.pack(anchor="w", padx=10, pady=(8, 4))
        self.trust_backup_button = ttk.Button(btnrow, text="备份后刷写（推荐）",
                                              style="Go.TButton", command=self._install_trust_backup)
        self.trust_backup_button.pack(side="left")
        self.trust_button = ttk.Button(btnrow, text="强刷（不备份）", command=self._install_trust)
        self.trust_button.pack(side="left", padx=8)
        ttk.Label(box3,
                  text="「备份后刷写」会先把更新器分区完整备份（约 24 MB，存到本次任务目录），校验通过后才写入 258 个扇区。",
                  style="Hint.TLabel", justify="left").pack(anchor="w", padx=10)
        self.ack_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(box3, variable=self.ack_var,
                        text="我已阅读风险说明，理解写入可能损坏更新器且没有自动回滚").pack(
            anchor="w", padx=10, pady=(0, 10))

        f.columnconfigure(0, weight=1)
        return f

    def _tab_rescue(self, parent):
        f = ttk.Frame(parent, padding=8)
        try:
            import sys as _sys
            _sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "rescue"))
            _sys.path.insert(0, r"D:\\A7R5\\_deps")
            from rescue_panel import RescuePanel
            RescuePanel(f, self._log).pack(fill="both", expand=True)
        except Exception as exc:
            ttk.Label(f, text="救砖面板加载失败：" + str(exc), foreground="#c62828").pack(anchor="w")
            ttk.Label(f, text="可改用 src/rescue/rescue_app.py", foreground="#666").pack(anchor="w")
        return f

    def _tab_help(self, parent):
        f = ttk.Frame(parent, padding=16)
        t = tk.Text(f, wrap="word", font=("Microsoft YaHei UI", 10), relief="flat",
                    background=self.cget("background"))
        sb = ttk.Scrollbar(f, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        t.insert("1.0", RISK)
        t.configure(state="disabled")
        return f

    # ----------------------------------------------------------------- engine
    def _run_engine(self, args, on_done, *, label=""):
        if self.busy:
            messagebox.showwarning("正在执行", "已有任务在执行，请等待完成。")
            return
        self.busy = True
        self.progress.configure(mode="indeterminate")
        self.progress.start(40)
        self._set_status(label or "正在执行…")
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        env.pop("PYTHONPATH", None)

        def worker():
            code = -1
            final = None
            try:
                self.proc = subprocess.Popen(
                    [str(PYTHON), "-B", "-X", "utf8", str(BOOTSTRAP)] + [str(a) for a in args],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    cwd=str(ENGINE), env=env, bufsize=1)
                for line in self.proc.stdout:
                    line = line.rstrip("\n")
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        self.events.put(("log", line, "dim"))
                        continue
                    if "progress" in record:
                        self.events.put(("log", record["progress"], "dim"))
                    elif "result" in record:
                        final = record["result"]
                    elif "error" in record:
                        self.events.put(("log", "错误：" + str(record["error"]), "err"))
                        final = record
                    else:
                        self.events.put(("log", json.dumps(record, ensure_ascii=False), "dim"))
                code = self.proc.wait()
            except Exception as exc:  # noqa: BLE001 - 界面必须展示失败而不退出
                self.events.put(("log", "启动引擎失败：%r" % (exc,), "err"))
            finally:
                self.proc = None
                self.events.put(("done", (code, final, on_done), label))

        threading.Thread(target=worker, daemon=True).start()

    def _pump(self):
        try:
            while True:
                kind, payload, tag = self.events.get_nowait()
                if kind == "log":
                    self._log(payload, tag)
                elif kind == "srcdone":
                    ok, text = payload
                    self.src_state.configure(text=text, style="Ok.TLabel" if ok else "Bad.TLabel")
                    self._set_status("原包已校验" if ok else "原包不匹配")
                elif kind == "done":
                    code, final, callback = payload
                    self.busy = False
                    self.progress.stop()
                    self.progress.configure(mode="determinate", value=0)
                    try:
                        callback(code, final)
                    except Exception as exc:  # noqa: BLE001
                        self._log("回调失败：%r" % (exc,), "err")
        except queue.Empty:
            pass
        self.after(80, self._pump)

    # ------------------------------------------------------------------- util
    def _log(self, text, tag=None):
        stamp = time.strftime("%H:%M:%S ")
        self.log.insert("end", stamp, "dim")
        self.log.insert("end", text + "\n", tag or ())
        self.log.see("end")

    def _clear_log(self):
        self.log.delete("1.0", "end")

    def _set_status(self, text, tag=None):
        self.status.configure(text=text)

    def _refresh_admin(self):
        if admin():
            self.admin_label.configure(text="管理员：已提升", style="Ok.TLabel")
            self.admin_button.state(["disabled"])
        else:
            self.admin_label.configure(text="管理员：未提升（设备写入需要）", style="Warn.TLabel")
            self.admin_button.state(["!disabled"])

    def _elevate(self):
        if admin():
            return
        if relaunch_elevated():
            self.destroy()
        else:
            messagebox.showerror("提权失败", "未能以管理员身份启动；请手动右键「以管理员身份运行」。")

    def _on_close(self):
        if self.busy:
            if not messagebox.askokcancel("任务进行中",
                                          "任务仍在执行。直接关闭界面不会中断引擎进程，"
                                          "但本次界面回执会丢失。\n\n确定关闭？"):
                return
        self.destroy()

    def _new_job(self, prefix):
        TASKS.mkdir(exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        job = TASKS / f"{stamp}-{prefix}"
        job.mkdir(parents=True, exist_ok=False)
        return job

    # --------------------------------------------------------------- firmware
    def _pick_source(self):
        path = filedialog.askopenfilename(title="选择官方 4.00 BODYDATA.DAT",
                                          filetypes=[("固件包", "*.DAT"), ("所有文件", "*.*")])
        if not path:
            return
        self.src_var.set(path)
        self.src_state.configure(text="正在校验摘要…", style="Hint.TLabel")
        self._set_status("正在校验官方原包…")
        threading.Thread(target=self._verify_source, args=(path,), daemon=True).start()

    def _verify_source(self, path):
        try:
            size = os.path.getsize(path)
            digest = sha256_file(path)
        except Exception as exc:  # noqa: BLE001
            self.events.put(("log", f"读取原包失败：{exc}", "err"))
            self.events.put(("srcdone", (False, "读取失败"), None))
            return
        ok = size == 754525608 and digest == OFFICIAL_SHA
        text = f"{size:,} 字节 · {digest[:16]}… · {'匹配官方 4.00' if ok else '不是本工具适配的官方 4.00'}"
        self.events.put(("srcdone", (ok, text), None))
        self.events.put(("log", "原包校验：" + text, "ok" if ok else "err"))

    def _pick_output(self):
        path = filedialog.asksaveasfilename(title="自定义固件包另存为",
                                            defaultextension=".DAT",
                                            initialfile="BODYDATA-custom.DAT",
                                            filetypes=[("固件包", "*.DAT")])
        if path:
            self.out_var.set(path)

    def _build_firmware(self):
        source = self.src_var.get().strip()
        output = self.out_var.get().strip()
        version = self.version_var.get().strip()
        if not source or not os.path.isfile(source):
            messagebox.showerror("缺少输入", "请先选择官方 4.00 原包。")
            return
        if not output:
            messagebox.showerror("缺少输出", "请选择输出文件位置。")
            return
        if not re.fullmatch(r"\d\.\d\d", version):
            messagebox.showerror("版本号无效", "版本号必须形如 4.06。")
            return
        features = {key: bool(self.feature_vars[key].get()) for key, _ in FEATURES}
        job = self._new_job("firmware")
        request = dict(source=source, output=output, features=features, version=version)
        req_path = job / "request.json"
        req_path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
        self._log("开始构建：功能组合 " + "".join("1" if features[k] else "0" for k, _ in FEATURES))
        self.fw_state.configure(text="构建中…", style="Hint.TLabel")
        self._run_engine(["firmware", req_path, job], self._firmware_done, label="正在构建固件包…")

    def _firmware_done(self, code, final):
        if isinstance(final, dict) and final.get("output") and not final.get("error"):
            self.fw_state.configure(text="已生成", style="Ok.TLabel")
            self._set_status("固件包已生成")
            self._log("输出：" + final["output"], "ok")
            if final.get("guide"):
                self._log("使用说明：" + final["guide"], "ok")
            messagebox.showinfo("完成",
                                "固件包已生成：\n%s\n\n把文件重命名为 BODYDATA.DAT，放到存储卡根目录，"
                                "插入 SLOT1，再从机身版本菜单进入软件更新。" % final["output"])
        else:
            self.fw_state.configure(text="失败", style="Bad.TLabel")
            self._set_status("构建失败")
            self._log("构建失败，保留任务目录以便核对。", "err")

    # ------------------------------------------------------------------ device
    def _need_admin(self):
        if admin():
            return True
        if messagebox.askyesno("需要管理员权限",
                               "设备操作需要管理员权限。\n现在以管理员身份重启本客户端吗？"):
            self._elevate()
        return False

    def _probe(self):
        if not self._need_admin():
            return
        self._log("运行设备自检（只读）…")
        self._run_engine(["probe"], self._probe_done, label="正在自检设备…")

    def _probe_done(self, code, final):
        self.probe_text.configure(state="normal")
        self.probe_text.delete("1.0", "end")
        if not isinstance(final, dict) or final.get("error") or "kind" not in final:
            self.probe_text.insert("end", "自检未通过：\n%s\n" % json.dumps(final, ensure_ascii=False, indent=2))
            self.probe_text.configure(state="disabled")
            self._log("设备自检未通过", "err")
            self.last_probe = None
            self._set_status("自检未通过")
            return
        self.last_probe = final
        lines = []
        lines.append("设备：%s   身份：%s" % (final.get("model") or final.get("observed_product"), final.get("kind")))
        lines.append("PID：%04x   location_id：0x%08x   端口链：%s" % (
            final.get("pid") or 0, final.get("location_id") or 0, final.get("ports")))
        lines.append("驱动服务：%s" % (", ".join(final.get("drivers") or []) or "（无）"))
        lines.append("媒体基线：%s" % (final.get("media") or "（WinUSB 下为空，属预期）"))
        if final.get("interface"):
            lines.append("接口指纹：%s" % json.dumps(final["interface"], ensure_ascii=False))
        if final.get("driver_error"):
            lines.append("驱动错误：%s" % final["driver_error"])
        lines.append("")
        lines.append("结论：%s" % final.get("next_step", ""))
        self.probe_text.insert("end", "\n".join(lines))
        self.probe_text.configure(state="disabled")
        good = bool(final.get("driver_ready"))
        self._set_status("自检通过" if good else "自检未就绪")
        self._log("设备自检：" + ("通过" if good else "未就绪"), "ok" if good else "warn")

    def _install_trust_backup(self):
        if not self._need_admin():
            return
        if not self.last_probe or not self.last_probe.get("driver_ready"):
            messagebox.showwarning("先做自检", "请先运行「设备自检」，确认驱动与接口指纹全部匹配。")
            return
        if not self.ack_var.get():
            messagebox.showwarning("未确认风险", "请先勾选风险确认。")
            return
        if not messagebox.askyesno(
                "备份后刷写",
                "将先完整备份更新器分区（约 24 MB），校验通过后再写入 258 个扇区。\n\n"
                "备份期间请保持供电与 USB 连接。继续？",
                icon="warning"):
            return
        job = self._new_job("trust-backup")
        self._trust_backup_job = job
        request = dict(kind="backup", run_id=uuid_hex())
        req_path = job / "request.json"
        req_path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
        self._log("开始备份更新器分区（写入前备份）…")
        self._run_engine(["device", req_path, job], self._trust_backup_done, label="正在备份更新器分区…")

    def _trust_backup_done(self, code, final):
        job = getattr(self, "_trust_backup_job", None)
        ok = isinstance(final, dict) and final.get("backup_complete") and final.get("task_complete")
        if not ok or job is None:
            self._set_status("备份未完成")
            self._log("备份未通过，已停止：未写入任何扇区。回执在任务目录。", "err")
            messagebox.showwarning("备份未完成", "备份未通过，已停止，未写入任何扇区。\n请检查连接与任务目录回执后再试。")
            return
        raw = job / str(final.get("backup_relative") or "session/partition1.logical.bin")
        if not raw.exists():
            self._log("找不到备份文件：" + str(raw), "err")
            return
        sha = hashlib.sha256(raw.read_bytes()).hexdigest()
        if sha != final.get("backup_sha256"):
            self._log("备份文件复核不一致，已停止", "err")
            return
        manifest = job / "backup-manifest.json"
        manifest.write_text(json.dumps({
            "kind": "backup", "task_complete": True, "device_IO": True, "simulation": False,
            "backup_sha256": sha, "backup_file": str(raw.resolve()),
            "preload_name": final.get("preload_name"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        self._log("备份完成：%s（sha256=%s…）" % (raw.name, sha[:16]), "ok")
        self._log("备份清单已生成，开始写入信任环境…", "warn")
        self._start_trust_update(manifest, force=False)

    def _install_trust(self):
        if not self._need_admin():
            return
        if not self.last_probe or not self.last_probe.get("driver_ready"):
            messagebox.showwarning("先做自检", "请先运行「设备自检」，确认驱动与接口指纹全部匹配。")
            return
        if not self.ack_var.get():
            messagebox.showwarning("未确认风险", "请先勾选风险确认。")
            return
        text = ("强刷模式：不备份，直接向相机更新器分区写入 258 个扇区（132,096 字节）。\n\n"
                "写入不可原子完成，断电或故障可能使更新器损坏，相机可能无法再启动。\n"
                "本操作不自动重试、不回滚、不自动清理。\n\n"
                "确认继续？")
        if not messagebox.askyesno("强刷确认", text, icon="warning"):
            return
        self._start_trust_update(None, force=True)

    def _start_trust_update(self, manifest, *, force):
        job = self._new_job("trust")
        request = dict(kind="update", run_id=uuid_hex(), force_install=bool(force))
        if manifest is not None:
            request["backup_manifest"] = str(manifest)
        req_path = job / "request.json"
        req_path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
        self._log("开始写入信任环境（%s，258 扇区）…" % ("强刷" if force else "已备份"), "warn")
        self._run_engine(["device", req_path, job], self._trust_done, label="正在写入信任环境…")

    def _trust_done(self, code, final):
        if isinstance(final, dict) and final.get("task_complete"):
            self._set_status("信任环境安装完成")
            self._log("安装完成：机内写入、回读与退出请求均已核实。", "ok")
            messagebox.showinfo("完成", "信任环境已安装。\n\n接下来可以用 SD 卡刷写自定义固件包。")
        else:
            self._set_status("安装未完成")
            self._log("安装未完成。请保留连接与现场，不要重试或拔插；回执已保存到任务目录。", "err")
            messagebox.showwarning("未完成",
                                   "本次任务未通过全部门槛，回执已保留。\n"
                                   "请不要立即重试，先核对任务目录中的 session 记录。")


def uuid_hex():
    import uuid
    return uuid.uuid4().hex


def main():
    if not PYTHON.exists():
        messagebox.showerror("安装不完整", "找不到内嵌解释器：\n%s" % PYTHON)
        return 1
    app = App()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
