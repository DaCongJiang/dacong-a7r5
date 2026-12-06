# A7R5 Studio · 二合一工具箱

面向 **Sony ILCE-7RM5（A7R V）** 的个人非商业研究工具，Windows 平台，包含两个模块：

- **固件工坊**：固件包解包 / 组件替换 / 重新打包与签名 / 功能补丁；
- **救砖恢复**：RP2040 UART 桥 → RAM 引导 → fastboot 分区备份 / 写回 / SD 卡触发更新。

> ⚠️ 本项目是**个人研究项目**，与索尼官方无关。免费提供、无任何担保。刷机有变砖风险，请先读完本文的「风险与免责」再动手。

---

## 目录结构

```
src/
  studio/          Studio 主程序（tkinter）
    app/           studio.pyw / 图标 / 启动脚本
    engine/        固件工坊引擎（打包、签名、补丁、DAT 编解码、设备通信）
  rescue/          救砖工具（RAM 引导、fastboot、分区读写、SD 触发）
assets/            接线图、Zadig 预设（第三方二进制资产请自备，见下）
docs/              使用说明、救砖流程、故障排查
```

## 功能

| 模块 | 功能 | 状态 |
|---|---|---|
| 救砖 | RP2040 UART RAM 引导（等 `[mira] fastboot ready`） | ✅ |
| 救砖 | fastboot 连接检查、版本/分区表读取 | ✅ |
| 救砖 | 分区只读探测、备份、写回、回读校验 | ✅ |
| 救砖 | SD 卡触发（写 `nflasha2` 的 dat4 / mode 文件） | ✅ 成功救砖过 |
| 救砖 | 一键救砖：引导 → 写触发位 → 校验 → **自动重启相机从卡更新** | ✅ |
| 固件 | 官方更新包解包、组件替换、重新打包 | ✅ |
| 固件 | 研究签名（自签包，需先安装信任环境） | ✅ |
| 固件 | 功能补丁（菜单/参数/外观等） | 研究性，部分生效 |

## 快速开始

### 1. 仅用救砖工具（推荐先跑这个）

```bat
cd src\rescue
python rescue_app.py --help
python rescue_app.py boot --port COM5
python rescue_app.py check
python rescue_app.py backup --output out\bk --partitions nflasha15 nflasha8 --sectors nflasha15=0x31200 nflasha8=0x2d00
```

只依赖 Python 标准库；不需要安装 Studio。

### 2. 运行 Studio

Studio 需要它的 `engine/`（含打包的 Python 运行时与第三方库）。本仓库只包含**源码**，发布版请自行打包：

```bat
python -m PyInstaller "src\rescue\A7R5 Studio.spec"
```

或直接用系统 Python 运行：

```bat
python src\studio\app\studio.pyw
```

> 代码里有作者本机的绝对路径（`D:\A7R5\...`），运行前请按你的目录修改：
> `src\studio\app\studio.pyw`（救砖页签的 import 路径）、`src\rescue\rescue_panel.py`（ASSETS 路径）、
> `src\studio\engine\profile.json` 等配置。

### 3. 需要自备的第三方资产

仓库**不包含**以下文件（版权原因），请自行获取并校验：

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `assets/fastboot.bin`（相机 RAM 载荷） | 29,900 B | `330ac322bd0e40a7bb4974f69a2667e7d59a25e59c1322339690f30a3ceadbdc` |
| `assets/uart_boot_v1.uf2`（RP2040 桥固件） | 153,088 B | `bfb657ce7d21c1ef7835a4b7574381ec94b4a06e494869380fe1ba2f97a26105` |

来源与许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。哈希不一致就不要用。

## 硬件（救砖）

- RP2040 开发板（刷 `uart_boot` UF2）；
- Sony Multi 15pin 转接：`2→GND`、`7→GP28`、`8→GP29`、`9→GP27`；`A1→+5V`、`A2→D-`、`A3→D+`、`A5→GND`；
- 接线图见 `assets/wiring.png`、`assets/wiring_app.png`、`assets/A7R5_救砖接线图.png`；
- 相机进 fastboot 后，用 Zadig 给 `18d1:4ee0` 安装 WinUSB（预设 `assets/zadig.ini`）。

## 风险与免责

1. **刷机/写分区可能变砖**，且不一定可逆；请先 `backup` 完整备份。
2. 安装研究签名信任环境后，**官方更新包将不再被相机接受**（除非恢复原厂更新器）。
3. 本项目不绕过 BootROM / 安全启动，也不提供任何官方固件。
4. 使用本项目造成的任何损失由使用者自行承担；作者不对数据丢失、设备损坏、保修失效负责。
5. 请遵守当地法律与索尼的最终用户许可协议；**仅供个人研究，禁止商业用途**。

## 许可证

代码以 **GNU GPL v3.0** 发布（见 [LICENSE](LICENSE)）。

由于项目包含/参考了 GPL-3.0 与“个人非商业”授权的上游代码，作者在此声明：**本项目仅供个人非商业研究使用**；任何再分发请保留上游署名与许可证，并遵守 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 中的条款。

## 致谢 / 参考项目

- [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) — 索尼相机 USB 协议与固件研究的基础工作
- [DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE) — RAM 载荷、RP2040 桥与 `fwtool`
- [Erlla/sony-a7m4-custom-firmware](https://github.com/Erlla/sony-a7m4-custom-firmware) — 服务模式 / libJit 原生代码执行思路
- [ArcaneLantern/a7iv-open-gate-test](https://github.com/ArcaneLantern/a7iv-open-gate-test) — open gate 内存补丁思路
- [Liwenru88/a7r5-rea](https://github.com/Liwenru88/a7r5-rea) — A7R5 fastboot / SD 触发研究
- [masterflai/pmca-re-reloaded](https://github.com/masterflai/pmca-re-reloaded) — PMCA-RE 的 Rust 重写（降级/救砖参考）
- [dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit) — fastboot 刷写工具链参考
- 以及所有在论坛、B站、闲鱼分享过接线与救砖经验的玩家

详细许可证与出处见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
