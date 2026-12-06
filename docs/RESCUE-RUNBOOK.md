# A7R5 救砖实录（2026-11-20 成功路径）

> 本文件记录一次真实救砖的完整步骤与踩坑，供软件实现参考。

## 0. 现场条件

- 相机：ILCE-7RM5（A7R V），砖因：刷入自编译 4.59（AP/CP 启动失败，重启循环）
- 桥：RP2040（Picoduino UNO），Multi 15pin 转接板，USB-C 母座
- 主机：Windows 10/11

## 1. 接线（已验证）

| RP2040 | Multi 焊盘 | 说明 |
|---|---|---|
| GP28 | 7 | 相机 RX |
| GP29 | 8 | 相机 TX |
| GP27 | 9 | 相机 RESET |
| GND | 2 | 信号地 |

| Multi 焊盘 | USB-C 母座 |
|---|---|
| A1 | +5V |
| A2 | D- |
| A3 | D+ |
| A5 | GND |

- 2 与 A5 **不连通是正常的**（信号地与 USB 地分离，在电脑端汇合）
- RP2040 的 5V/3V3 不接相机；相机自带电池
- 两条 USB：RP2040 → 电脑（COMx）；USB-C 母座 → 电脑（fastboot 数据）

## 2. RP2040 固件：必须是 v1

**关键教训**：Erlla 仓库的 `uart_boot.ino.uf2`（sha `c004d752…`）是 **v2**，握手回 `uart_boot 2`，
但用 v1 主机协议发送 64 条记录后相机毫无反应（UART 0 字节、无 fastboot）。

改用 David 源码自编的 **v1** 固件（`uart_boot 1`）后，同样流程一次成功。

构建方式：

- 源码：`ILCE-7M4-RE/tools/uart_boot/uart_boot.ino` + `serialboot.pio.h`
- 顶部加 `#define OPEN_DRAIN 1`（不要加 `UART_TX`）
- Arduino IDE / arduino-cli，核心 **Arduino-Pico 6.3.0**，板型 `Waveshare RP2040 Zero`
- 产物：`uart_boot_v1.ino.uf2`（约 153 KB）

## 3. RAM 引导（主机侧时序）

```
CMD_PING(1)         -> 期望 "uart_boot 1"
CMD_RESET(2)        -> 复位脉冲
CMD_CARRIER(3, [1]) -> 开载波
sleep 0.5s
64 × CMD_BLOB(4, record)   # 每条后 sleep 0.0144s；每条约 117ms 传完
CMD_CARRIER(3, [0])
CMD_BAUD(5, u32 115200)
```

- 记录格式：`frame(kind, value, data) = <u32 len=10+len(data), u16 kind, u32 value> + data + crc32(body)`
- 首帧 `0x123,0`；数据帧 `1, 0xFE020000+off, 512B`；token 帧；`0xFFFF, START`；`0, 0xDEADBEEF`；末帧 `0x123,0`
- 64 条记录的 SHA-256 应为 `3604be189345d85deb701d22f145b8b7a28d606186ec287751a677ccbb9c2ebb`
- 成功标志：USB 出现 `18d1:4ee0`（fastboot 0.5）

## 4. 确认 fastboot 与分区表

```
version: 0.5
oem partition:
  nflasha1  @0x80     0xbf80  fat    ← 更新器
  nflasha2  @0xc000   0xa000  fat    ← 设置/触发位（20 MiB）
  nflasha3  @0x16000  0x25800 fat    ← AVCAM
  nflasha5  @0x41800  0x96000 wbi2
  nflasha8  @0xec000  0x20000 fat    ← CP
  nflasha15 @0x1be000 0x165800 ext2  ← AP
```

## 5. 读备份 nflasha2（必做）

```
oem partition dump nflasha2 0 0xa000
upload
```
得到 20,971,520 字节镜像。

## 6. 写触发位（核心）

nflasha2 是 **FAT12**（不是 FAT32）！

- 根目录 /updater 下：
  - `dat4`：2 字节 BCD 版本（本例 `59 04` = 4.59）
  - 触发：改写为 **`00 00`**
  - 创建空文件 `MODE`、`MODE5`（attr 0x20，cluster 0，size 0）占用空闲目录项

### sparse 格式（致命坑）

必须使用原项目格式，**不是** Android 标准 sparse：

- 块大小 **512 字节**
- 头部：`<I4H4I` = magic `0xED26FF3A`, 1, 0, 28, 12, 512, blocks(=总扇区数), chunks, 0
- 每个 chunk：`<2H2I` = kind, 0, n, total
  - RAW（`0xCAC1`）：total = 12 + n*512，后跟数据
  - DONT_CARE（`0xCAC3`）：total = 12
- **必须覆盖整个分区**：未变化的块用 DONT_CARE 显式跳过
- 总大小 ≤ 524288

用 Android 标准 sparse（4096 块、只含变化块）会被相机按 512 块错误解释，
把数据写到扇区 0 起，**破坏引导区/FAT**。本次曾因此写坏扇区 0–15。

## 7. 写回与校验

```
download:<sparse 长度>
flash:nflasha2
```
- 成功回显 `wrote N sectors to nflasha2` / `flash:nflasha2 OK`
- 再 `oem partition dump nflasha2 0 0xa000` + `upload` 全量回读，与目标镜像逐字节一致

若回读不一致（例如上一次写坏残留），用"当前设备状态 → 目标状态"的差异再生成一次 sparse 写回，
直到回读一致。

## 8. SD 卡准备

- 文件系统：**exFAT**（或 FAT32）；**NTFS 相机不认**（本次卡为 NTFS，更新器只能报错闪灯）
- 根目录：`BODYDATA.DAT`（全大写），754,525,608 字节
- 本次使用回滚包：4.48 内容 + 版本号 4.60，sha256 `c1e37a9c…`

## 9. 触发更新

```
reboot
```

相机重启后由自带更新器读取 SD 卡并安装；正常更新时闪灯节奏与故障码不同，安装约 3–6 分钟，
期间不可断电。

## 10. 现象对照

| 现象 | 含义 |
|---|---|
| 握手 `uart_boot 2` | 固件是 Erlla v2，与 v1 主机协议不兼容（换 v1） |
| 复位后相机重启 | 复位线有效 |
| 传输时 7 号电压 3.1V→0/1V 跳变 | RP2040 正在发送 |
| UART 0 字节 + 无 fastboot | 相机未进入串行引导（先查固件版本） |
| 慢闪 1 + 快闪 4 / 慢 7 + 快 7 / 12 闪 | 故障码，通常是更新器读不到卡或包无效 |
| 更新时"正常闪灯" | 更新进行中，等待即可 |

## 11. 备份文件位置

```
D:\A7R5\A7R5-RESCUE\rescue-data\nflasha2.logical.bin   # 原始 20 MiB
D:\A7R5\A7R5-RESCUE\rescue-data\nflasha2.trigger.bin   # 目标（dat4=0 + mode/mode5）
D:\A7R5\A7R5-RESCUE\rescue-data\nflasha2.after*.bin    # 各次回读
D:\A7R5\rollback\BODYDATA-4.48-as-4.60.DAT             # 回滚包
D:\A7R5\dl\card-BODYDATA.DAT                            # 卡上原文件（旧包）
```

---

## 12. 2026-11-20 后续：4.65 上机成功

**背景**：4.59（sha `92f5a72c…`）曾把相机刷砖，砖因未查清。4.65（sha `b1439701…`）是重新构建的
AP/CP（与 4.59 二进制不同），经**相机菜单系统更新**安装成功，全部功能正常。

### 4.65 包信息

```
D:\A7R5\release\firmware-465\BODYDATA.DAT
sha256  b14397013a80702ec49a7356c35281139cfbb2b9f92c403af8cc516f666cff25
bytes   754,525,608
state   OFFLINE_SIGNED_UNVERIFIED_CANDIDATE（离线签名，安装后才算实机验证）
```

组件：

| 组件 | 字节 | sha256 |
|---|---|---|
| AP | 97,517,568 | c37638c0… |
| CP | 17,617,008 | c1df5238… |
| AVCAM | 12,958,672 | c83007a0… |

对照 4.59（砖）：AP 97,583,104 / `8520dfb1…`，CP `aee3916a…` —— **两者不是同一份二进制**。

### 安装方式（本次成功）

相机菜单 → 系统更新 → 从存储卡更新。卡需 **exFAT/FAT32**，根目录 `BODYDATA.DAT`；
当前版本低于包版本即可（本次 4.01 → 4.65）。**不需要触发位**。

### 功能验证（用户确认）

- 版本号 4.65 ✅
- 自定义快门声 ✅
- 比例（1.618 / 2.39 / 5:4 / 1.85 等）✅
- 滤镜 / C1–C6 / FL2-FL3 ✅
- 拍照、连拍、录像正常 ✅

### 结论

- 4.59 的砖是**该次构建特有**，不是版本线问题；
- 恢复包（桌面 4.01，sha `f4dded90…`）保持有效，作为最低版本兜底；
- 后续升级优先用系统更新（无需 fastboot），只有开不了机时才用 SD 触发 + fastboot 链路。

### 恢复资产清单

```
C:\Users\DaCong\Desktop\BODYDATA.DAT        4.01 恢复包（已验证救砖）
D:\A7R5\release\firmware-465\BODYDATA.DAT   4.65 当前版本
D:\A7R5\release\firmware-448\BODYDATA.DAT   4.48 稳定基线
D:\A7R5\rollback\BODYDATA-4.48-as-4.60.DAT  4.60 回滚包（备用）
```
