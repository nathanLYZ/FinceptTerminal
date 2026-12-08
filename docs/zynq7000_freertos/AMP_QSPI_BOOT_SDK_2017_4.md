# 路线 A（QSPI Flash 启动）：SDK 2017.4 FreeRTOS AMP 双核

目标：上电从 **板上 QSPI Flash** 启动（俗称 Flash 启动），而不是 SD 卡。

和 SD 启动的关系：

| 项 | SD 启动 | QSPI Flash 启动 |
|----|---------|-----------------|
| `BOOT.bin` 内容 | 相同：FSBL → (bit) → cpu0 → cpu1 | **相同** |
| 双核拉起 | 相同：CPU0 写 `0xFFFFFFF0` + `SEV` | **相同** |
| 介质 | SD 卡 FAT 根目录 | 板上 QSPI 芯片 |
| 拨码 | Boot Mode = **SD** | Boot Mode = **QSPI** |
| 写入方式 | 拷贝文件到卡 | **Program Flash** 烧录 |

> 应用、`lscript`、拉核代码请先按  
> [`AMP_SD_BOOT_SDK_2017_4.md`](./AMP_SD_BOOT_SDK_2017_4.md) §2–§4 做完；  
> 本文只讲 **Flash 特有** 的硬件、烧录与拨码。

Zynq-7000 上「Flash 启动」多数板卡指 **QSPI**；少数用 NAND/NOR，流程类似但工具选项不同，下文以 **QSPI** 为准。

---

## 总流程

```
（与 SD 相同）建 FSBL + app_cpu0 + app_cpu1，做好 BOOT.bin
    → Vivado PS 使能 QSPI，FSBL 按 QSPI 配置编译
    → SDK Program Flash 把 BOOT.bin 烧进 QSPI
    → 拨码切 QSPI → 上电
```

---

## 1. 硬件 / Vivado 差异（相对 SD）

1. Block Design 里 Zynq PS：**启用 QSPI**（MIO 按板卡手册接好）。
2. SDIO 可以保留（方便以后切回 SD 调试），但 **QSPI 启动不依赖 SD**。
3. 重新 Generate / Export Hardware（含 bitstream 若有）→ 更新 SDK Hardware Platform。
4. **重建 `amp_fsbl`**（模板仍选 **Zynq FSBL**）。  
   FSBL 会根据 HDF 里的启动外设去读 QSPI；不要用「只为 SD 配过、从未重建」的旧 FSBL。

应用 `app_cpu0` / `app_cpu1` **不用改**（链接地址、拉核逻辑与 SD 完全一样）。

---

## 2. 制作 `BOOT.bin`（与 SD 相同）

分区顺序不变：

1. `amp_fsbl.elf`（bootloader）
2. `*.bit`（可选）
3. `app_cpu0.elf`
4. `app_cpu1.elf`

GUI：`Xilinx Tools → Create Boot Image`  
或 bif：

```bif
the_ROM_image:
{
  [bootloader] amp_fsbl.elf
  system.bit
  app_cpu0.elf
  app_cpu1.elf
}
```

```bash
bootgen -image amp_qspi.bif -o i BOOT.bin -w on
```

---

## 3. 烧进 QSPI（Flash 核心步骤）

### 3.1 SDK GUI（推荐）

1. 板卡接 **JTAG**，先把拨码切到 **JTAG**（或手册要求的烧录模式；很多板烧 Flash 时仍用 JTAG 通路）。
2. `Xilinx Tools → Program Flash`
3. 大致选项：
   - **Image File**：刚生成的 `BOOT.bin`
   - **Flash Type**：选你板子的 QSPI（如 `qspi_single` / `qspi-x4-single`，以板卡与 Vivado 配置为准）
   - **Offset**：通常 `0x0`（BootROM 从 Flash 基址读 FSBL）
4. Program，等完成。

### 3.2 xsdb / 命令行（可选）

SDK Shell 里用 `program_flash`（参数随器件略有差异），例如：

```text
program_flash -f BOOT.bin -offset 0 -flash_type qspi_single
```

具体 `-flash_type` 以 SDK 对该板的提示为准。

---

## 4. 拨码并冷启动

1. 断电。
2. Boot Mode 拨到 **QSPI**（查板卡手册；ZC702 等开发板有明确拨码表）。
3. 上电，串口 **115200 8N1**。

预期与 SD 相同：

```text
[CPU0] FSBL handed off, starting CPU1 @ 0x01100000
[CPU0] alive
[CPU1] alive
```

---

## 5. Flash 专用排障

| 现象 | 原因 | 处理 |
|------|------|------|
| 完全无打印 | 非 QSPI 拨码 / 未烧成功 / FSBL 未配 QSPI | 查 BOOT_MODE、重烧、重建 FSBL |
| Program Flash 失败 | JTAG、Flash 型号、电压 | 核对 Flash Type；先 Program FPGA 验证 JTAG |
| 只有旧版本行为 | 烧到错误 offset / 未擦净 | offset=0；必要时先 Erase 再 Program |
| 能 SD 起、QSPI 不起 | FSBL 仍按 SD 外设编、或 QSPI MIO 错 | 更新 HDF、重建 FSBL、核对原理图 MIO |
| 双核表现与 SD 不一致 | 一般不是 Flash 问题 | 仍查 lscript / `CPU1_ENTRY` / bif 是否含 cpu1 |

---

## 6. 验收清单（QSPI AMP）

- [ ] PS 已使能 QSPI；FSBL 基于该 HDF 重建  
- [ ] `BOOT.bin` 顺序：FSBL → (bit) → cpu0 → cpu1  
- [ ] Program Flash 成功，offset `0x0`  
- [ ] 拨码为 QSPI；冷启后双核周期性输出  
- [ ] 断电再上电可重复（不依赖 SD 卡）  

---

## 7. 和 SD 怎么选

- **开发期**：SD 更快（改完拷文件即可）。  
- **量产 / 无卡槽**：QSPI Flash。  
- 同一套 AMP 工程可同时支持两种启动：只换 **BOOT.bin 写入目标 + 拨码**，应用代码不必分叉。

---

## 参考

- UG585 Boot Mode / QSPI  
- SD 主路径（应用与 bif）：[`AMP_SD_BOOT_SDK_2017_4.md`](./AMP_SD_BOOT_SDK_2017_4.md)  
- 总步骤：[`AMP_SDK_2017_4_STEPS.md`](./AMP_SDK_2017_4_STEPS.md)
