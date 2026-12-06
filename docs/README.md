# A7R5 救砖工具（Windows）

不依赖 macOS。包含 RAM 引导、fastboot 连接检查、只读探测、分区备份、分区写回。

## 文件

| 文件 | 说明 |
|---|---|
| `A7R5Rescue.exe` | 主程序（PyInstaller onedir） |
| `_internal/` | 运行时（含打包的 assets） |
| `assets/fastboot.bin` | 相机 RAM 载荷，SHA-256 `330ac322…`（已验证） |
| `assets/uart_boot.ino.uf2` | RP2040 桥固件，SHA-256 `c004d752…` |
| `assets/zadig.ini`、`A7M4-Fastboot.cfg` | WinUSB 驱动预设 |
| `r5_boot.py` / `usb_fastboot.py` / `serial_com.py` | 源码（可审计） |

## 准备

1. **刷 RP2040**：按住 BOOTSEL 插电脑，出现 `RPI-RP2` 盘，把 `assets/uart_boot.ino.uf2` 拖进去。
2. **接线**（Sony Multi 15pin）：`2→GND`、`7→GP28`、`8→GP29`、`9→GP27`；`A1→+5V`、`A2→D-`、`A3→D+`、`A5→GND`。
3. **装驱动**：相机进 fastboot 后，用 Zadig 给 `18d1:4ee0` 装 WinUSB（`assets/zadig.ini` 是预设）。

## 命令

```bat
A7R5Rescue.exe boot --port COM5                 :: RAM 引导（等 [mira] fastboot ready）
A7R5Rescue.exe check                            :: 版本 + 分区表
A7R5Rescue.exe probe --output out\probe-001     :: 只读：SDM2 + nflasha2 首扇区
A7R5Rescue.exe backup --output out\bk --partitions nflasha15 nflasha8 --sectors nflasha15=0x31200 nflasha8=0x2d00
A7R5Rescue.exe flash --partition nflasha15 --file appFw.so --sectors 0x31200 --output out\flash-001
A7R5Rescue.exe verify --partition nflasha15 --file appFw.so --sectors 0x31200 --output out\verify-001
```

`flash` 会要求输入 `WRITE` 确认，写后自动回读比对。

## 当前界限

- `boot/check/probe/backup/flash/verify` 已实现；
- **SD 触发（写 nflasha2 让相机更新器装 SD 包）尚未移植**——这一步需要 R5 的 FAT/sparse 逻辑，正在做；
- 目前的可选救援路径：直接 `flash` 写回 `nflasha15`/`nflasha8`/`nflasha3`（实验性，需先 `backup` 并核对）。
