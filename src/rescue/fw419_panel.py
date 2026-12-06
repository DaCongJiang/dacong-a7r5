"""4.19 十模块固件工坊面板（嵌进 Studio）：plan / build / verify。"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

REPO = Path(r"D:\A7R5\a7r5-rea")
COMPOSE = REPO / "a7r5-firmware-features" / "compose.py"
PRESET = REPO / "a7r5-firmware-features" / "presets" / "full-4.19.json"
PYTHON = Path(r"D:\A7R5\build\engine\python\python.exe")
DEPS = Path(r"D:\A7R5\_deps")
OFFICIAL = Path(r"D:\A7R5\release\BODYDATA.DAT")
OUT_ROOT = REPO / ".local"

MODULES = [
    ("look24", "24 槽自定义滤镜"),
    ("look-fl2-fl3", "FL2 / FL3"),
    ("look-factory-six", "C1–C6 六款外观"),
    ("lens-af-compat", "镜头 AF 兼容"),
    ("photo-aspect-ratios", "十档画幅"),
    ("photo-framing-markers", "构图标记"),
    ("photo-electronic-shutter-sound", "电子快门声"),
    ("video-ntsc-prompt", "关 NTSC 提示"),
    ("color-r6-st", "R6 ST 色彩"),
    ("color-awb-priority", "AWB 优先"),
]


class Fw419Panel(ttk.Frame):
    def __init__(self, parent, log):
        super().__init__(parent, padding=10)
        OUT_ROOT.mkdir(parents=True, exist_ok=True)
        self.log = log
        self.base = tk.StringVar(value=str(OFFICIAL))
        self.mode = tk.StringVar(value="full")
        self.version = tk.StringVar(value="4.19")
        self.outdir = tk.StringVar(value=str(OUT_ROOT / "build-4.19"))
        self.bundle = tk.StringVar(value="")
        self.modules = {mid: tk.BooleanVar(value=False) for mid, _ in MODULES}
        self._build()

    def _build(self):
        ttk.Label(self, text="4.19 十模块固件工坊（离线构建）",
                  font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w")
        ttk.Label(self, text="原厂 4.00 BODYDATA.DAT：").pack(anchor="w", pady=(8, 0))
        row = ttk.Frame(self)
        row.pack(anchor="w", fill="x")
        ttk.Entry(row, textvariable=self.base, width=86).pack(side="left")
        ttk.Button(row, text="选择…", command=self._pick_base).pack(side="left", padx=6)

        ttk.Label(self, text="组合方式：").pack(anchor="w", pady=(8, 0))
        r = ttk.Frame(self)
        r.pack(anchor="w")
        ttk.Radiobutton(r, text="全功能预设（十模块 + 双组声音）", value="full",
                        variable=self.mode).pack(side="left")
        ttk.Radiobutton(r, text="自定义勾选", value="custom",
                        variable=self.mode).pack(side="left", padx=12)

        box = ttk.LabelFrame(self, text="模块（自定义模式用）", padding=6)
        box.pack(anchor="w", fill="x", pady=6)
        for i, (mid, name) in enumerate(MODULES):
            ttk.Checkbutton(box, text=f"{mid} · {name}", variable=self.modules[mid]).grid(
                row=i // 2, column=i % 2, sticky="w", padx=4, pady=2)

        out = ttk.LabelFrame(self, text="输出", padding=6)
        out.pack(anchor="w", fill="x", pady=6)
        r1 = ttk.Frame(out)
        r1.pack(anchor="w")
        ttk.Label(r1, text="版本号：").pack(side="left")
        ttk.Entry(r1, textvariable=self.version, width=8).pack(side="left")
        ttk.Label(r1, text="   输出目录：").pack(side="left")
        ttk.Entry(r1, textvariable=self.outdir, width=60).pack(side="left")
        ttk.Button(r1, text="选择…", command=self._pick_out).pack(side="left", padx=6)
        r2 = ttk.Frame(out)
        r2.pack(anchor="w", pady=(4, 0))
        ttk.Label(r2, text="校验目录（build 输出）：").pack(side="left")
        ttk.Entry(r2, textvariable=self.bundle, width=56).pack(side="left")
        ttk.Button(r2, text="选择…", command=self._pick_bundle).pack(side="left", padx=6)

        bar = ttk.Frame(self)
        bar.pack(anchor="w", pady=8)
        ttk.Button(bar, text="① 预览组合（plan）", command=self.run_plan).pack(side="left")
        ttk.Button(bar, text="② 构建（build）", command=self.run_build).pack(side="left", padx=8)
        ttk.Button(bar, text="③ 校验（verify）", command=self.run_verify).pack(side="left")
        ttk.Label(bar, text="（build 约几分钟，产出 754MB DAT）", foreground="#666").pack(side="left", padx=8)

    # ---------- 选择 ----------
    def _pick_base(self):
        p = filedialog.askopenfilename(title="选择官方 4.00 BODYDATA.DAT",
                                       filetypes=[("DAT", "*.DAT"), ("所有文件", "*.*")])
        if p:
            self.base.set(p)

    def _pick_bundle(self):
        p = filedialog.askdirectory(title="选择 build 输出目录（必须在 a7r5-rea\\.local 下）",
                                    initialdir=str(OUT_ROOT))
        if p:
            self.bundle.set(p)

    def _pick_out(self):
        p = filedialog.askdirectory(title="选择输出目录（必须在 a7r5-rea\\.local 下）",
                                    initialdir=str(OUT_ROOT))
        if p:
            self.outdir.set(p)

    def _config(self):
        if self.mode.get() == "full":
            return PRESET
        mods = [m for m, v in self.modules.items() if v.get()]
        if not mods:
            messagebox.showerror("错误", "自定义模式请至少勾选一个模块")
            return None
        cfg = Path(r"D:\A7R5\A7R5-RESCUE\fw419-custom.json")
        cfg.write_text(json.dumps({"base": "ilce-7rm5-4.00", "modules": mods},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
        return cfg

    # ---------- 执行 ----------
    def _run(self, args, log_path):
        env = {**os.environ, "PYTHONPATH": str(DEPS), "PYTHONUTF8": "1"}
        cmd = [str(PYTHON), "-X", "utf8", "-u", "-B", str(COMPOSE), *args]
        with open(log_path, "w", encoding="utf-8") as fh:
            r = subprocess.run(cmd, cwd=str(REPO), env=env,
                               stdout=fh, stderr=subprocess.STDOUT)
        out = Path(log_path).read_text(encoding="utf-8", errors="replace")
        return r.returncode, out

    def run_plan(self):
        cfg = self._config()
        if cfg is None:
            return
        self._bg(self._plan, cfg)

    def _plan(self, cfg):
        rc, out = self._run(["plan", "--config", str(cfg), "--base", self.base.get()],
                            r"D:\A7R5\A7R5-RESCUE\fw419-plan.json")
        self._report("plan", rc, out, r"D:\A7R5\A7R5-RESCUE\fw419-plan.json")

    def run_build(self):
        cfg = self._config()
        if cfg is None:
            return
        raw = self.outdir.get().strip()
        out_dir = Path(raw) if raw else (OUT_ROOT / f"build-{self.version.get()}")
        try:
            out_dir.resolve().relative_to(OUT_ROOT.resolve())
        except ValueError:
            fixed = OUT_ROOT / (out_dir.name or f"build-{self.version.get()}")
            self.log(f"[4.19] 输出必须在 {OUT_ROOT} 下，已自动改为 {fixed}")
            out_dir = fixed
            self.outdir.set(str(out_dir))
        if out_dir.exists() and any(out_dir.iterdir()):
            messagebox.showerror("错误", f"输出目录必须为空或不存在：\n{out_dir}")
            return
        self.outdir.set(str(out_dir))
        self._bg(self._do_build, cfg, out_dir)

    def _do_build(self, cfg, out_dir):
        self.log(f"[4.19] build → {out_dir}（几分钟，请耐心）")
        rc, out = self._run(["build", "--config", str(cfg), "--base", self.base.get(),
                             "--version", self.version.get(), "--output", str(out_dir)],
                            r"D:\A7R5\A7R5-RESCUE\fw419-build.log")
        self._report("build", rc, out, r"D:\A7R5\A7R5-RESCUE\fw419-build.log")
        if rc == 0:
            self.bundle.set(str(out_dir))
            self.log("[4.19] build 完成，可以直接点 ③ 校验")

    def run_verify(self):
        b = self.bundle.get().strip()
        if not b or not Path(b).exists():
            messagebox.showerror("错误", "请先 build，或填写已生成的输出目录")
            return
        try:
            Path(b).resolve().relative_to(OUT_ROOT.resolve())
        except ValueError:
            messagebox.showerror("错误", f"校验目录也必须在 {OUT_ROOT} 下：\n{b}")
            return
        self._bg(self._verify, b)

    def _verify(self, b):
        rc, out = self._run(["verify", "--base", self.base.get(), "--bundle", b],
                            r"D:\A7R5\A7R5-RESCUE\fw419-verify.log")
        self._report("verify", rc, out, r"D:\A7R5\A7R5-RESCUE\fw419-verify.log")

    # ---------- 辅助 ----------
    def _bg(self, fn, *a):
        def run():
            try:
                fn(*a)
            except Exception as exc:
                self.log(f"[4.19] 异常：{exc}")

        threading.Thread(target=run, daemon=True).start()

    def _report(self, name, rc, out, path):
        lines = out.splitlines()
        self.log(f"[4.19] {name} rc={rc}  output={len(out)}B  行数={len(lines)}")
        for line in lines[-25:]:
            self.log("  " + line)
        self.log(f"[4.19] {name} 完整输出：{path}")
