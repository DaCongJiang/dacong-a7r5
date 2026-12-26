# DaCong A7R5（A7R5 Studio）· 索尼 A7 R V 第三方固件工具

> [!WARNING]
> **使用前必读（第 1 遍）**：刷机有风险，可能导致**变砖、无法开机、数据丢失、保修失效**。请先完整备份再操作；接线错误可能损坏相机与电脑。仅操作本人合法持有或已获授权的设备。

> [!WARNING]
> **使用前必读（第 2 遍）**：刷机有风险，可能导致**变砖、无法开机、数据丢失、保修失效**。请先完整备份再操作；接线错误可能损坏相机与电脑。仅操作本人合法持有或已获授权的设备。

> [!WARNING]
> **使用前必读（第 3 遍）**：刷机有风险，可能导致**变砖、无法开机、数据丢失、保修失效**。请先完整备份再操作；接线错误可能损坏相机与电脑。仅操作本人合法持有或已获授权的设备。

> [!IMPORTANT]
> 本项目为个人非商业研究，与索尼无隶属、授权或背书关系；软件按“现状”提供，不附带任何担保。继续使用即表示你已阅读并接受上述全部内容。

**机型基线：ILCE-7RM5（A7 R V）；固件构建仅适配索尼官方 4.00 的 `BODYDATA.DAT`（754,525,608 字节）。**

**Windows 便携版，解压即用，无需安装 Python；设备写入与救砖需要管理员权限。**

## 功能概览

| 模块 | 功能 | 依赖 |
|---|---|---|
| 固件工坊 | 以官方 4.00 原包为输入，组合功能补丁、重新打包并签名 | 自备官方 4.00 原包 |
| 设备维护 | 设备自检；安装信任环境（写入更新器 258 扇区），提供「备份后刷写」与「强刷」 | WinUSB 驱动、管理员权限 |
| 救砖恢复 | RP2040 UART 引导、分区备份/写回、写触发位并自动重启从 SD 卡更新 | RP2040 小板、接线、Zadig |
| 底层引擎 | DAT 编解码、ext2 读写、模板渲染、libJit/SSH 通道 | 随包运行时 |

## 一、安装信任环境（每台相机一次）

安装后，相机只接受用本工具研究身份签名的更新包；索尼官方更新包将不再被接受。

1. 相机开机，用数据线连接电脑，机身上选择「海量存储器 / MSC」；
2. 打开 `A7R5 Studio.exe`（UAC 选“是”；启动器异常时用 `启动.bat`）；
3. **设备维护** → **运行设备自检**，确认驱动与接口指纹匹配；
4. 点 **备份后刷写（推荐）**：先完整备份更新器分区（约 24 MB），sha256 校验通过后再写入 258 扇区；
5. 显示“安装完成”即可。

> [!NOTE]
> 需要恢复官方更新能力时，须先恢复原厂更新器；本工具不提供一键回滚。

## 二、构建与刷入固件

| 步骤 | 操作 | 说明 |
|---|---|---|
| 1 | 准备官方 4.00 `BODYDATA.DAT` | 版权原因不随包提供，需自行获取 |
| 2 | 固件工坊 →「选择…」载入原包 | 版本或大小不符会被拒绝 |
| 3 | 勾选功能 →「开始构建固件包」 | FL2/FL3 菜单、自定义外观、关闭 NTSC 提示、电子快门声音 |
| 4 | 产物改名为 `BODYDATA.DAT` 放 SD 卡根目录 | exFAT / FAT32 |
| 5 | 卡插卡槽 1，相机菜单执行「软件更新」 | 更新由相机原厂更新器完成 |

> [!NOTE]
> 机身是否接纳某个版本号，由相机自身的准入规则决定，本工具不保证。

## 三、救砖（RP2040 + Fastboot）

需要 **RP2040 小板 + 改装线**（接线图见 `assets/wiring.png`、`assets/wiring_app.png`），普通 USB 线不能代替。

1. RP2040 刷入 `assets/uart_boot_v1.uf2`；
2. 按接线图接好，插电脑；
3. 打开软件 → **救砖恢复**：
   - ① 检测连接（RP2040 / fastboot）
   - ② 备份分区（强烈建议，不要跳过）
   - ③ 把写好固件的卡插入卡槽 1
   - ④ 点「我已放入存储卡，开始刷写」
4. 工具写入触发位并校验后，自动重启相机，从卡安装固件。

<details>
<summary>系统要求与驱动</summary>

- Windows 10 / 11 64 位；
- 设备写入、救砖需要管理员权限；
- 设备维护 / 救砖需先用 **Zadig** 为相机 USB 接口安装 **WinUSB** 驱动（`assets/zadig.ini` 为预设）；
- 解压路径建议使用英文，避免中文与空格。

</details>

<details>
<summary>救砖能力与边界</summary>

- 支持：RAM 引导、fastboot 连接检查、分区只读探测、分区备份 / 写回 / 回读校验、SD 触发更新；
- 写入的是分区级数据，不覆盖 BootROM 或其它处理器；
- 备份不保证所有故障均可恢复；固定地址补丁只能用于对应基线，不能按相近版本号套用。

</details>

## 常见问题

| 问题 | 处理 |
|---|---|
| 双击没反应 | 右键「以管理员身份运行」，或双击 `启动.bat` |
| 杀毒软件报毒 | PyInstaller 打包常被误报，添加信任 |
| 自检不通过 | 确认相机在 MSC 模式、数据线正常、WinUSB 驱动已装（`assets/zadig.ini`） |
| 构建报“需要官方 4.00 原包” | 输入文件版本或大小不符，换官方 4.00 包 |
| 装完信任环境后官方包不被接受 | 预期行为，只认本工具签名的包 |
| 救砖连不上 | 检查 RP2040 固件是否为 `uart_boot_v1`、接线与 COM 口 |

## 更新日志

### v1.0.3（2026-12-26）

- 修复 v1.0.2 stock-absent 清理阶段退出 64：cleanup 模板的 CAPTURE_SUMMARY 补上 ` preload=absent-v1`（与 capture 输出一致），仅重编 `capture-cleanup-stock-absent.so`。
- 新增逐设备信任路径：整分区前像不在两种固定 profile 时，用 `perdevice_trust.analyze()` 只读校验本次备份并生成该设备自己的 candidate 与 258 行 plan，再用 `trust-profile-template.so` 的占位数据槽即时实例化（固定 zlib 1.2.12）。校验不过仍拒绝。
- 新模板 `trust-profile-template.so` 由 v1.0.2 stock-absent gate 重编，保留 stock_absence 检查与 40 MiB 门槛。
- 逐设备模板未实机验证。

### v1.0.2（2026-12-23）

- 修复原厂 4.00 相机没有 `/etc/ld.so.preload` 时「备份后刷写」报 0x10000006 的问题：仅在 `/etc` 与 `/tmp` 的 preload 都只返回 0x10000006 时改用 stock-absent 模板，机内用 stat() 两次确认四条路径 -ENOENT 且父目录身份稳定后才继续；读取成功或其他错误仍按原流程处理。
- 新增 stock-absent 模板（capture / cleanup / trust，支持 reference-v1、stock-v1 两种前像），保留 v1.0.1 的 40 MiB 内存门槛；可读基线的模板不变。
- 修正信任写入 43 诊断的 memory_required_kib 核对值 65536 → 40960。
- 未在实机运行 stock-absent 模板（离线测试见 out_v102_report.md）。

### v1.0.1（2026-12-19）

- 修复机内可用内存 40–64 MiB 时「备份后刷写」被拒（备份退出码 46 / 信任写入退出码 43）；
- 备份与信任写入载荷的可用内存门槛由 64 MiB 调整为 40 MiB，错误文案同步更新；
- 其余流程与强制模式（32 MiB）未改动。

### v1.0（2026-12-06）

- 首次发布：信任环境安装、固件构建与签名、SD 卡刷写、RP2040 救砖；
- 设备维护提供「备份后刷写」与「强刷」两种模式；
- 救砖流程：检测 → 备份（可跳过）→ 插卡 → 自动重启刷写；
- 软件内含完整操作说明与免责声明。

## 文档与链接

| 要做什么 | 入口 |
|---|---|
| 下载发布包 | [Releases](https://github.com/DaCongJiang/dacong-a7r5/releases) |
| 操作步骤 | 软件内「使用说明」页 |
| 救砖流程与接线 | 压缩包 `assets/`、`README-使用说明.txt` |
| 第三方组件与许可 | [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |
| 参与开发 | [CONTRIBUTING.md](CONTRIBUTING.md) |

## 声明与许可

本仓库公开原创主机源码、说明与工具链，不包含索尼官方固件、机身备份或第三方二进制载荷；这些内容需使用者自行合法取得。

发布包内含研究用签名密钥对（共享身份）：**私钥已公开，任何人都能签名；使用该公钥的更新器不再能通过签名辨认发布者。** 请自行审核包内容；如需独立信任身份，请生成自己的密钥并离线保存私钥。

本项目原创内容采用 **GNU GPL v3.0**（见 [LICENSE](LICENSE)）；仅供个人非商业研究使用。第三方内容依其原许可处理，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 参考项目与致谢

感谢以下公开研究为本项目提供参考：

| 项目 | 参考内容 |
|---|---|
| [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) | 索尼相机 USB 协议、更新器与固件研究基础 |
| [DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE) | 串行启动、RP2040 桥、Fastboot payload 与 fwtool |
| [Erlla/sony-a7m4-custom-firmware](https://github.com/Erlla/sony-a7m4-custom-firmware) | 服务模式 / libJit 原生代码执行与安装流程参考 |
| [ArcaneLantern/a7iv-open-gate-test](https://github.com/ArcaneLantern/a7iv-open-gate-test) | 内存补丁与菜单开放思路 |
| [Liwenru88/a7r5-rea](https://github.com/Liwenru88/a7r5-rea) | A7R5 Fastboot 与 SD 触发研究 |
| [Hearts-Ace/sony-a7r5-custom-firmware](https://github.com/Hearts-Ace/sony-a7r5-custom-firmware) | A7R5 固件补丁与色彩参数参考 |
| [masterflai/pmca-re-reloaded](https://github.com/masterflai/pmca-re-reloaded) | 降级 / 救砖工具参考 |
| [dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit) | Fastboot 刷写工具链参考 |

同时感谢所有在论坛、B站、闲鱼公开分享接线与救砖经验的玩家。

## 参与贡献

欢迎通过 Issue 或 Pull Request 提交问题与改进。新增基线请附输入哈希与修改依据；**请勿提交官方固件、机身备份、个人私钥或第三方二进制载荷**。详见 [CONTRIBUTING.md](CONTRIBUTING.md)。
