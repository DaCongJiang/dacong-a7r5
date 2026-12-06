# 第三方组件与参考项目

本项目**不包含**任何索尼官方固件、相机分区备份、设备私钥或第三方二进制载荷。  
以下列出参考/依赖的上游项目及其许可证；如某项标注「未包含」，使用前请自行获取并遵守其许可证。

## 一、代码与思路来源

| 上游项目 | 用途 | 许可证 | 本仓库是否包含其代码 |
|---|---|---|---|
| [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) | 索尼相机 USB 协议、更新器研究；`engine/vendor/` 下的 PMCA 相关模块 | GPL-3.0（见 `src/studio/engine/notices/PMCA-LICENSE`） | 是（源码） |
| [DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE) | RAM 载荷、RP2040 UART 桥协议、`fwtool` 固件解密思路 | 以原仓库 LICENSE 为准 | 否（仅参考，未复制二进制） |
| [Erlla/sony-a7m4-custom-firmware](https://github.com/Erlla/sony-a7m4-custom-firmware) | 服务模式 / libJit 原生代码执行、内存补丁思路 | GPL-3.0 | 否（仅参考思路） |
| [ArcaneLantern/a7iv-open-gate-test](https://github.com/ArcaneLantern/a7iv-open-gate-test) | open gate 内存补丁、菜单开放思路 | 以原仓库为准 | 否（仅参考思路） |
| [Liwenru88/a7r5-rea](https://github.com/Liwenru88/a7r5-rea) | A7R5 fastboot、SD 触发逻辑（`sd_trigger.py` 来源） | 个人非商业授权 | 是（源码，已标注） |
| [Hearts-Ace/sony-a7r5-custom-firmware](https://github.com/Hearts-Ace/sony-a7r5-custom-firmware) | A7R5 固件补丁/构建参考 | 以原仓库为准 | 否（仅参考） |
| [masterflai/pmca-re-reloaded](https://github.com/masterflai/pmca-re-reloaded) | 降级 / 救砖工具参考 | 以原仓库为准 | 否（仅参考） |
| [dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit) | fastboot 刷写工具链参考 | 以原仓库为准 | 否（仅参考） |

## 二、运行时依赖（发布版打包，源码仓库不含二进制）

| 组件 | 用途 | 许可证 | 备注 |
|---|---|---|---|
| libusb-1.0 | USB 通信 | LGPL-2.1 | 发布版附带 DLL；许可证见 `src/studio/engine/notices/libusb-COPYING` |
| PyUSB | libusb 的 Python 封装 | MIT | 见 `src/studio/engine/notices/PyUSB-LICENSE` |
| typing_extensions / cffi | Python 运行时依赖 | MIT / MIT | 发布版附带，源码仓库不含 |
| OpenSSH sftp-server / ssh 组件 | 相机上的文件通道 | BSD 系 | 发布版附带，源码仓库不含；版权见 `src/studio/engine/notices/sftp-COPYRIGHT` |
| Python 3.14 运行时 | 打包运行时 | PSF License | 发布版附带，源码仓库不含 |

## 三、需要用户自备的第三方资产

以下文件因版权原因不随仓库分发，请自行获取并**校验哈希**后再使用：

| 文件 | 大小 | SHA-256 | 来源 |
|---|---|---|---|
| `fastboot.bin` | 29,900 B | `330ac322bd0e40a7bb4974f69a2667e7d59a25e59c1322339690f30a3ceadbdc` | DavidBuchanan314/ILCE-7M4-RE 及 Erlla 的移植说明 |
| `uart_boot_v1.uf2` | 153,088 B | `bfb657ce7d21c1ef7835a4b7574381ec94b4a06e494869380fe1ba2f97a26105` | 同上（RP2040 桥固件） |

> 哈希不一致请不要使用；不同版本可能对应不同的相机型号/固件。

## 四、明确不包含的内容

- 索尼官方 `BODYDATA.DAT` 或任何官方固件；
- 自制固件包（含官方内容）；
- 相机分区备份（`nflasha*`、`cnflasha*`）、序列号、`/setting` 数据；
- 签名私钥（`*.pem`）、设备密钥、信任环境私钥；
- 用户 `tasks/`、日志、探针输出。

## 五、致谢

感谢所有在论坛、B站、闲鱼、GitHub 上公开分享接线、救砖与固件研究经验的玩家；  
特别感谢「蓝色土豆」在救援板硬件思路上的分享。
