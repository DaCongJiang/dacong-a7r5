# A7R5 Studio · 第三方固件工具（Windows）

面向 **索尼 ILCE-7RM5（A7 R V）** 的第三方固件工具链：信任环境安装、固件包构建与签名、SD 卡刷写、UART/fastboot 救砖。

面向有一定电脑基础的用户：会解压、会用管理员权限、能按文档安装驱动。详细操作步骤见软件内「使用说明」页。

## ⚠️ 免责声明

**刷机有风险，可能导致相机变砖、数据丢失、保修失效。请先备份，再操作。**

**刷机有风险，可能导致相机变砖、数据丢失、保修失效。请先备份，再操作。**

**刷机有风险，可能导致相机变砖、数据丢失、保修失效。请先备份，再操作。**

本项目为个人非商业研究，与索尼官方无关；软件按“现状”提供，不附带任何担保，作者不对任何直接或间接损失承担责任。继续使用即表示你已理解并接受上述全部内容。

---

## 功能概览

| 模块 | 功能 | 依赖 |
|---|---|---|
| 固件工坊 | 以官方 4.00 `BODYDATA.DAT` 为输入，组合功能补丁、重新打包并签名 | 自备官方 4.00 原包 |
| 设备维护 | 设备自检；安装信任环境（更新器 258 扇区），支持「备份后刷写」与「强刷」 | WinUSB 驱动、管理员权限 |
| 救砖恢复 | RP2040 UART 引导、分区备份/写回、写触发位并自动重启从 SD 卡更新 | RP2040 小板、接线、Zadig |
| 底层引擎 | DAT 编解码、ext2 读写、模板渲染、libJit/SSH 通道 | 随包运行时 |

## 系统要求

- Windows 10 / 11 64 位，部分功能需要管理员权限；
- 设备维护与救砖需要先用 **Zadig** 给相机 USB 接口安装 **WinUSB** 驱动（`assets/zadig.ini` 为预设）；
- 固件构建需要自备 **官方 4.00 的 `BODYDATA.DAT`**（754,525,608 字节），版权原因不随包提供。

## 兼容性与限制

- 固件构建仅适配官方 4.00 原包，其他版本会被拒绝；
- **APS-C 4K60 / 4K120 尚未实现**：固件层缺少对应的传感器高速读出模式，未获硬件证实，强行选择会导致黑屏/重启，不建议尝试；
- 安装信任环境后，相机不再接受索尼官方更新包，且不提供一键回滚；
- 救砖依赖 RP2040 桥与 fastboot 驱动，未接相机时无法验证硬件流程；
- 发布包内含研究用签名密钥对（共享身份），请勿商业分发或二次售卖。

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
