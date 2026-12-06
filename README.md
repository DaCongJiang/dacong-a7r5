# A7R5 Studio · 第三方固件工具（Windows）

面向 **索尼 ILCE-7RM5（A7 R V）** 的第三方固件工具链：信任环境安装、固件包构建与签名、SD 卡刷写、UART/fastboot 救砖。

适合**有一定电脑基础**的用户：会解压、会用管理员权限、能看懂设备管理器与驱动安装。不需要会写代码，但需要按步骤操作并理解风险。

> ## ⚠️ 免责声明（第 1 遍）
> 本项目为个人非商业研究，与索尼官方无关。刷机可能导致**变砖、数据丢失、保修失效**，一切后果由使用者自行承担。继续使用即表示你已理解并接受。

---

## 功能概览

| 模块 | 功能 | 依赖 |
|---|---|---|
| 固件工坊 | 以官方 4.00 `BODYDATA.DAT` 为输入，组合功能补丁、重新打包并签名 | 自备官方 4.00 原包 |
| 设备维护 | 设备自检；安装信任环境（写入更新器 258 扇区），支持「备份后刷写」与「强刷」 | WinUSB 驱动、管理员权限 |
| 救砖恢复 | RP2040 UART 引导、分区备份/写回、写触发位并自动重启从 SD 卡更新 | RP2040 小板、接线、Zadig |
| 底层引擎 | DAT 编解码、ext2 读写、模板渲染、libJit/SSH 通道 | 随包运行时 |

## 系统要求

- Windows 10 / 11 64 位；
- 需要管理员权限的功能：设备维护（写入）、救砖（fastboot）；
- 设备维护与救砖需要先用 **Zadig** 给相机 USB 接口安装 **WinUSB** 驱动（`assets/zadig.ini` 为预设）；
- 固件构建需要自备 **官方 4.00 的 `BODYDATA.DAT`**（754,525,608 字节），版权原因不随包提供。

## 快速开始

### 1. 解压与启动

- 解压到**英文路径**（例如 `D:\Camera-Tool`），避免中文与空格；
- 双击 `A7R5 Studio.exe`，UAC 弹窗选“是”；
- 启动器异常时，可双击 `启动.bat`（直接调用内置运行时）。

### 2. 安装信任环境（每台相机一次）

1. 相机开机，USB 连接，机身上选择「海量存储器 / MSC」；
2. 设备维护 →「运行设备自检」，确认驱动与接口指纹匹配；
3. 点「**备份后刷写（推荐）**」：先完整备份更新器分区（约 24 MB），校验通过后再写入；
4. 安装完成后，相机只接受本工具签名（研究身份）的更新包，**官方更新包将不再被接受**。

> 需要恢复官方更新能力时，须先恢复原厂更新器；本工具不提供一键回滚。

### 3. 构建并刷入固件包

1. 固件工坊 →「选择…」载入官方 4.00 `BODYDATA.DAT`；
2. 勾选功能（FL2/FL3 菜单、自定义外观、关闭 NTSC 提示、电子快门声音），或使用 4.19 十模块工坊；
3.「开始构建固件包」，产物为签名的 `BODYDATA.DAT`；
4. 将产物放入 SD 卡根目录（exFAT/FAT32），插入卡槽 1，相机菜单执行「软件更新」。

### 4. 救砖（刷坏/无法开机）

1. RP2040 刷入 `assets/uart_boot_v1.uf2`，按 `assets/wiring.png` 接线；
2. 救砖恢复 →「① 检测连接」；
3.「② 备份分区…」（强烈建议，至少备份 `nflasha15`/`nflasha8`）；
4. 将写好固件的卡插入卡槽 1 →「④ 我已放入存储卡，开始刷写」；
5. 工具写入触发位并校验后，自动重启相机，从卡安装固件。

## 兼容性与限制

- 固件构建仅适配**官方 4.00 原包**；其他版本会被拒绝；
- APS-C 4K60/120 尚未实现（缺传感器高速读出模式，未获硬件证实）；
- 部分功能补丁只对特定固件版本生效；
- 救砖依赖 RP2040 桥与 fastboot 驱动，未接相机时无法验证硬件流程；
- 发布包内含研究用签名密钥对（共享身份）：请勿用于商业分发或二次售卖。

## 常见问题

**启动器无反应**：检查 UAC 是否被拦截；或改用 `启动.bat`。
**杀毒软件报毒**：PyInstaller 打包常被误报，添加信任。
**自检不通过**：确认相机处于 MSC 模式、数据线正常、WinUSB 驱动已安装。
**构建报“需要官方 4.00 原包”**：输入文件版本或大小不符。
**安装后官方包不被接受**：预期行为，见上文。

> ## ⚠️ 免责声明（第 2 遍）
> 刷机、写分区均可能失败且不可逆。请先备份再操作；作者不对变砖、数据丢失、保修失效或任何间接损失承担责任。

## 参考项目与致谢

本项目的协议研究、载荷与工具链思路来自以下公开工作，特此致谢（许可证与出处详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）：

- [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) —— 索尼相机 USB 协议与更新器研究基础
- [DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE) —— RAM 载荷、RP2040 UART 桥、fwtool
- [Erlla/sony-a7m4-custom-firmware](https://github.com/Erlla/sony-a7m4-custom-firmware) —— 服务模式 / libJit 原生代码执行
- [ArcaneLantern/a7iv-open-gate-test](https://github.com/ArcaneLantern/a7iv-open-gate-test) —— 内存补丁与菜单开放思路
- [Liwenru88/a7r5-rea](https://github.com/Liwenru88/a7r5-rea) —— A7R5 fastboot 与 SD 触发研究
- [Hearts-Ace/sony-a7r5-custom-firmware](https://github.com/Hearts-Ace/sony-a7r5-custom-firmware) —— A7R5 固件补丁参考
- [masterflai/pmca-re-reloaded](https://github.com/masterflai/pmca-re-reloaded) —— 降级/救砖工具参考
- [dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit) —— fastboot 工具链参考

以及所有在论坛、B站、闲鱼公开分享接线与救砖经验的玩家。

## 许可证

代码以 **GNU GPL v3.0** 发布（见 [LICENSE](LICENSE)）；仅供个人非商业研究使用。

> ## ⚠️ 免责声明（第 3 遍）
> **刷机有风险，操作需谨慎。** 本工具按“现状”提供，不附带任何担保；使用前请确认你已备份并理解全部风险。
