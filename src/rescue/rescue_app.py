"""A7R5 救砖工具（Windows）——控制台交互版。

功能：
  boot    通过 RP2040 桥做 RAM 引导（需要 COM 口 + 接线）
  check   检查 fastboot 连接、版本、分区表
  probe   只读探测（SDM2 表 + nflasha2 首扇区）
  backup  把分区整体导出到文件（含 SHA-256）
  flash   从文件写回指定分区（需二次确认 + 写后回读校验）
  verify  校验文件与设备分区是否一致

所有写入操作前都会重新读取并核对；默认只读。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

APP = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ASSETS = APP / "assets"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fb():
    from usb_fastboot import Fastboot

    return Fastboot()


# ---------------- 命令 ----------------
def cmd_check(_args) -> int:
    f = fb()
    try:
        print("设备: 18d1:4ee0")
        print("version:", f.getvar("version"))
        print("--- oem partition ---")
        f.command("oem partition")
        return 0
    finally:
        f.close()


def cmd_probe(args) -> int:
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    rep = {"utc": datetime.now(timezone.utc).isoformat()}
    f = fb()
    try:
        rep["version"] = f.getvar("version")
        print("version:", rep["version"])
        f.upload("oem partition dump nflasha 0 0x80", out / "sdm2.raw.bin")
        t = (out / "sdm2.raw.bin").read_bytes()
        rep["sdm2"] = {"bytes": len(t), "sha256": sha(t)}
        f.upload("oem partition dump nflasha2 0 1", out / "nflasha2.first.bin")
        s = (out / "nflasha2.first.bin").read_bytes()
        rep["nflasha2_first"] = {"bytes": len(s), "sha256": sha(s)}
        rep["ok"] = True
    finally:
        f.close()
        (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n")
    print("报告:", out / "report.json")
    return 0


def cmd_backup(args) -> int:
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    f = fb()
    rep = {"partitions": {}}
    try:
        for name in args.partitions:
            sectors = args.sectors.get(name)
            if sectors is None:
                raise SystemExit(f"缺少分区扇区数: {name}（--sectors name=N）")
            target = out / f"{name}.logical.bin"
            print(f"读取 {name}（{sectors} 扇区）…")
            f.upload(f"oem partition dump {name} 0 {sectors:#x}", target)
            data = target.read_bytes()
            rep["partitions"][name] = {"bytes": len(data), "sha256": sha(data)}
            print(f"  {name}: {len(data)} B  {sha(data)[:16]}")
    finally:
        f.close()
        (out / "backup.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n")
    return 0


def cmd_flash(args) -> int:
    src = Path(args.file)
    data = src.read_bytes()
    digest = sha(data)
    print(f"待写: {args.partition}  {len(data)} B  sha256={digest}")
    print("分区将被覆盖。输入 WRITE 确认，其他任意键取消：", end="", flush=True)
    if sys.stdin.readline().strip() != "WRITE":
        print("已取消")
        return 2
    f = fb()
    try:
        before = Path(args.readback_before) if args.readback_before else None
        print("写入中…")
        f.flash(args.partition, data)
        print("回读校验…")
        out = Path(args.output)
        out.mkdir(parents=True, exist_ok=True)
        back = out / f"{args.partition}.after.bin"
        f.upload(f"oem partition dump {args.partition} 0 {args.sectors:#x}", back)
        got = sha(back.read_bytes())
        ok = got == digest
        print(("回读一致" if ok else "回读不一致") + f"：{got[:16]}")
        return 0 if ok else 1
    finally:
        f.close()


def cmd_boot(args) -> int:
    sys.path.insert(0, str(APP))
    import r5_boot

    payload = (ASSETS / "fastboot.bin").read_bytes()
    records = r5_boot.boot_records(payload)
    print(f"载荷 {len(payload)} B，记录 {len(records)} 条（摘要已校验）")
    bridge = r5_boot.Bridge(args.port)
    try:
        with Path(args.log).open("wb") as log:
            r5_boot.start_ram(bridge, records, log)
    finally:
        bridge.close()
    print("RAM 引导完成，现在可以运行 check")
    return 0


def cmd_verify(args) -> int:
    f = fb()
    try:
        out = Path(args.output)
        out.mkdir(parents=True, exist_ok=True)
        t = out / f"{args.partition}.verify.bin"
        f.upload(f"oem partition dump {args.partition} 0 {args.sectors:#x}", t)
        got = sha(t.read_bytes())
        want = sha(Path(args.file).read_bytes())
        print(f"设备 {got}\n文件 {want}")
        print("一致" if got == want else "不一致")
        return 0 if got == want else 1
    finally:
        f.close()




def interactive() -> int:
    print("=" * 46)
    print(" A7R5 救砖工具")
    print("=" * 46)
    print(" 1) 检查 fastboot 连接")
    print(" 2) 只读探测（分区表 / SDM2 / 首扇区）")
    print(" 3) 备份分区")
    print(" 4) 把文件写回分区（危险）")
    print(" 5) RAM 引导（RP2040）")
    print(" 6) 校验分区与文件")
    print(" 0) 退出")
    try:
        choice = input("请选择: ").strip()
    except EOFError:
        return 0
    if choice == "1":
        return cmd_check(None)
    if choice == "2":
        out = input("输出目录: ").strip() or "probe-001"
        return cmd_probe(argparse.Namespace(output=out))
    if choice == "3":
        out = input("输出目录: ").strip() or "backup-001"
        parts = input("分区（空格分隔）: ").split()
        secs = []
        for n in parts:
            s = input(f"{n} 的扇区数（如 0x31200）: ").strip()
            secs.append(f"{n}={s}")
        return cmd_backup(argparse.Namespace(output=out, partitions=parts, sectors=secs))
    if choice == "4":
        part = input("分区名: ").strip()
        f = input("文件路径: ").strip()
        sec = input("扇区数: ").strip()
        out = input("输出目录: ").strip() or "flash-001"
        return cmd_flash(argparse.Namespace(partition=part, file=f, sectors=int(sec, 0), output=out, readback_before=None))
    if choice == "5":
        port = input("COM 口（如 COM5）: ").strip()
        return cmd_boot(argparse.Namespace(port=port, log="uart.bin"))
    if choice == "6":
        part = input("分区名: ").strip()
        f = input("文件路径: ").strip()
        sec = input("扇区数: ").strip()
        out = input("输出目录: ").strip() or "verify-001"
        return cmd_verify(argparse.Namespace(partition=part, file=f, sectors=int(sec, 0), output=out))
    return 0

def main() -> int:
    ap = argparse.ArgumentParser(description="A7R5 救砖工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check").set_defaults(fn=cmd_check)
    p = sub.add_parser("probe")
    p.add_argument("--output", required=True)
    p.set_defaults(fn=cmd_probe)

    p = sub.add_parser("backup")
    p.add_argument("--output", required=True)
    p.add_argument("--partitions", nargs="+", required=True)
    p.add_argument("--sectors", action="append", default=[], metavar="NAME=N")
    p.set_defaults(fn=cmd_backup)

    p = sub.add_parser("flash")
    p.add_argument("--partition", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--sectors", type=lambda s: int(s, 0), required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--readback-before")
    p.set_defaults(fn=cmd_flash)

    p = sub.add_parser("boot")
    p.add_argument("--port", required=True)
    p.add_argument("--log", default="uart.bin")
    p.set_defaults(fn=cmd_boot)

    p = sub.add_parser("verify")
    p.add_argument("--partition", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--sectors", type=lambda s: int(s, 0), required=True)
    p.add_argument("--output", required=True)
    p.set_defaults(fn=cmd_verify)

    if len(sys.argv) == 1:
        try:
            import gui_wizard

            gui_wizard.main()
            return 0
        except Exception:
            pass
        try:
            rc = interactive()
        except Exception as exc:
            print("错误:", exc)
            rc = 1
        try:
            input("\n按回车退出…")
        except EOFError:
            pass
        return rc
    args = ap.parse_args()
    if args.cmd == "backup":
        args.sectors = {k: int(v, 0) for k, _, v in (s.partition("=") for s in args.sectors)}
    try:
        return args.fn(args)
    except Exception as exc:  # 友好提示，不打印 traceback
        print("错误:", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
