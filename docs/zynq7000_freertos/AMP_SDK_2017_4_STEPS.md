# 路线 A 细化：Vivado / SDK 2017.4 上 FreeRTOS AMP 双核

适用：你已有 **Vivado 2017.4** 硬件工程，软件用 **Xilinx SDK 2017.4**，BSP 为 **`freertos901_xilinx`（FreeRTOS 9.0.1）**。

> **启动介质专文：**  
> - SD（开发推荐）：[`AMP_SD_BOOT_SDK_2017_4.md`](./AMP_SD_BOOT_SDK_2017_4.md)  
> - QSPI Flash（量产常见）：[`AMP_QSPI_BOOT_SDK_2017_4.md`](./AMP_QSPI_BOOT_SDK_2017_4.md)  
> 本文保留工程拆分、链接脚本、拉核代码与 JTAG 备选。

目标（最小可运行）：

1. CPU0、CPU1 各跑一份 FreeRTOS
2. FSBL 从启动介质装两个 ELF；CPU0 通过 `0xFFFFFFF0` + `SEV` 拉起 CPU1
3. 串口证明双核都在跑
4. （可选）SharedIPC + SGI

> 这是 **AMP**，不是 SMP：两个 ELF、两套调度器；2017.4 默认工具链下最稳。

---

## 0. 开始前确认

| 项 | 你要准备好 |
|----|------------|
| 板卡 | Zynq-7000 开发板（ZC702 / MicroZed / 自制板等） |
| Vivado | 2017.4，已能综合实现并导出 **HDF** |
| SDK | 与 Vivado 同版本的 **SDK 2017.4** |
| 串口 | USB-UART 驱动、终端 115200 8N1（按板卡） |
| 下载 | JTAG（建议先 JTAG 调通，再做 SD/QSPI 启动） |

术语：

- **HDF**：Vivado 导出的硬件描述（`*.hdf`）
- **FSBL**：一级启动加载
- **AMP**：每核独立镜像

---

## 1. Vivado：导出硬件

1. 打开你的 Vivado 2017.4 工程，确认 Block Design 里 **Zynq PS** 已配置（至少 UART、DDR、启用双核——Zynq-7000 PS 默认双核）。
2. `Generate Bitstream`（若只要 PS 软件调试，也可先不下载 bit，但平台仍建议完整）。
3. `File → Export → Export Hardware...`
   - 勾选 **Include bitstream**（有 PL 时建议勾）
   - 得到 `*.hdf`
4. `File → Launch SDK`（或手动打开 SDK 2017.4，指向同一 workspace）

---

## 2. SDK：导入硬件平台

1. SDK：`File → New → Application Project` 会引导建平台；或  
   `File → New → Board Support Package` / 先 `File → New → Hardware Platform Specification` 指向 HDF。
2. 确认 Hardware Platform 里能看到 `ps7_cortexa9_0`、`ps7_cortexa9_1`。

建议工程命名（示例）：

| 工程 | 作用 |
|------|------|
| `zynq_amp_hw` | Hardware Platform（HDF） |
| `zynq_amp_fsbl` | FSBL（后面做 SD/QSPI 启动时用） |
| `app_cpu0` | FreeRTOS @ CPU0 |
| `app_cpu1` | FreeRTOS @ CPU1 |
| `bsp_cpu0` | FreeRTOS BSP for CPU0 |
| `bsp_cpu1` | FreeRTOS BSP for CPU1 |

---

## 3. 为 CPU0 建 FreeRTOS 应用

1. `File → New → Application Project`
2. Project name：`app_cpu0`
3. Hardware Platform：选上一步平台
4. Processor： **`ps7_cortexa9_0`**
5. OS Platform： **`freertos901_xilinx`**（名称以 SDK 列表为准）
6. Template：先选 **Empty Application** 或 FreeRTOS Hello World（随后改代码）
7. Finish 后 SDK 会生成对应 BSP（如 `app_cpu0_bsp`）

### 3.1 改 CPU0 链接脚本（关键）

打开 `app_cpu0/src/lscript.ld`（或 BSP 生成的 linker script）：

**示例（TBD，按你板 DDR 改）：**

```text
CPU0 镜像：0x00100000 起，长度例如 0x01000000（16MB）或更大
```

要点：

- `_STACK_SIZE` / `_HEAP_SIZE` 按任务需要加大
- **不要**和 CPU1 镜像区间重叠

可在 `lscript.ld` 里确认类似：

```ld
/* 示意，以 SDK 生成脚本为准 */
MEMORY
{
   ps7_ddr_0 : ORIGIN = 0x00100000, LENGTH = 0x01000000
}
```

---

## 4. 为 CPU1 建 FreeRTOS 应用

1. 再 `New → Application Project` → `app_cpu1`
2. Processor： **`ps7_cortexa9_1`**
3. OS：同样 **`freertos901_xilinx`**
4. Empty Application / Hello World

### 4.1 改 CPU1 链接脚本（关键）

```text
CPU1 镜像：0x01100000 起（示例），与 CPU0 不重叠
```

```ld
/* 示意 */
MEMORY
{
   ps7_ddr_0 : ORIGIN = 0x01100000, LENGTH = 0x01000000
}
```

> 地址只是模板。最终以你 DDR 大小与 FSBL 加载布局为准。  
> 文档设计里的 `0x04100000` 也可，只要两边一致、不踩脚。

### 4.2 CPU1 的 FreeRTOS / 启动注意

- CPU1 **不要**再做整片 PS 的重复危险初始化（某些 BSP 初始化会碰 SCU/DDR）。  
  2017.4 FreeRTOS BSP 对 AMP 常需定义 **`USE_AMP`**（若你的 BSP tcl/文档有此选项）：
  - 在 BSP settings 里查找 `USE_AMP` / `amp` 相关，对 **CPU1 BSP 置 1**
  - 作用通常是：避免二次初始化 SCU 等（参见 XAPP1079 思路）
- 若 BSP 无该选项：至少保证 CPU1 `main` 里不做 FSBL 已做完的 DDR 重配；出问题再对照 XAPP1079。

---

## 5. 最小应用代码

### 5.1 CPU1：先能自己 blink/打印（后被拉起）

`app_cpu1/src/main.c` 示意：

```c
#include "FreeRTOS.h"
#include "task.h"
#include "xil_printf.h"

static void prvHelloTask(void *pv)
{
    (void)pv;
    for (;;) {
        xil_printf("[CPU1] alive\r\n");
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

int main(void)
{
    xTaskCreate(prvHelloTask, "hi1", 256, NULL, 2, NULL);
    vTaskStartScheduler();
    for (;;) { }
}
```

### 5.2 CPU0：初始化 + 拉起 CPU1 + 自己打印

`app_cpu0/src/main.c` 示意：

```c
#include "FreeRTOS.h"
#include "task.h"
#include "xil_printf.h"
#include "xil_io.h"
#include "xil_mmu.h"

#define CPU1_START_ADR   0xFFFFFFF0U
#define CPU1_ENTRY       0x01100000U  /* 必须 = CPU1 lscript ORIGIN / 入口 */

static void Boot_StartCpu1(void)
{
    /* UG585：先写入口，再 SEV。入口须 32-bit 对齐的 ARM-32 代码 */
    Xil_Out32(CPU1_START_ADR, CPU1_ENTRY);
    dsb();
    sev();
}

static void prvHelloTask(void *pv)
{
    (void)pv;
    for (;;) {
        xil_printf("[CPU0] alive\r\n");
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

int main(void)
{
    /*
     * 可选：若 IPC 将来放 OCM 高段，对 0xFFFF0000 做 non-cache 映射。
     * 且勿破坏 0xFFFFFE00–0xFFFFFFF0 启动保留区。
     * 最小拉核阶段可先不做。
     */

    xil_printf("[CPU0] starting CPU1 at 0x%08x\r\n", CPU1_ENTRY);
    Boot_StartCpu1();

    xTaskCreate(prvHelloTask, "hi0", 256, NULL, 2, NULL);
    vTaskStartScheduler();
    for (;;) { }
}
```

**务必核对：** `CPU1_ENTRY` == `app_cpu1` 链接起始/入口（看 map 文件里的入口符号地址）。

---

## 6. 第一次调试（JTAG，最容易）

目标：不依赖 SD 启动，用 SDK 把两个 ELF 下到 DDR。

### 6.1 下载 bitstream（若有 PL）

`Xilinx Tools → Program FPGA`

### 6.2 先跑 CPU0？还是双核一起？

推荐流程：

1. **Run As → Launch on Hardware** 只验证 `app_cpu0` 能打印（可先注释 `Boot_StartCpu1`）。
2. 再启用拉核：需要 **CPU1 镜像已在 DDR `CPU1_ENTRY`**。

SDK 2017.4 常用做法：

**方法 1：Debug Configuration 双核**

1. `Run → Debug Configurations...`
2. 建 **Xilinx C/C++ application (System Debugger)** 或双应用调试配置（视 SDK 界面）
3. 指定：
   - Application for `ps7_cortexa9_0` → `app_cpu0.elf`
   - Application for `ps7_cortexa9_1` → `app_cpu1.elf`
4. 下载后：**先复位/停住 CPU1**，让 CPU0 执行到 `Boot_StartCpu1`，再 `SEV` 唤醒  
   （若配置会同时跑两核，可能 CPU1 已不在 WFE——见下文排障）

**方法 2：XSCT 脚本（更可控）**

在 SDK 的 XSCT Console 大致流程（地址按你的改）：

```tcl
connect
targets
# 选 APU / CPU0
source <path-to>/ps7_init.tcl
ps7_init
ps7_post_config

# 下载两个 ELF 到 DDR（不立刻跑 CPU1）
dow app_cpu0.elf
dow -data app_cpu1.elf 0x01100000
# 或 dow app_cpu1.elf（若 ELF 自带正确 VMA）

con
# CPU0 跑起来后会写 0xFFFFFFF0 并 SEV
```

具体 `targets` 编号以你板子 `targets` 输出为准。

### 6.3 成功判据

串口应交替或并行看到：

```text
[CPU0] starting CPU1 at 0x01100000
[CPU0] alive
[CPU1] alive
[CPU0] alive
[CPU1] alive
...
```

---

## 7. 排障（2017.4 AMP 高频问题）

| 现象 | 可能原因 | 处理 |
|------|----------|------|
| 只有 CPU0 打印 | CPU1 ELF 没下到正确地址 | 查 `CPU1_ENTRY` 与 `lscript`/`dow` 地址 |
| 拉核后死机 | 入口非 ARM-32 / 未对齐 | 确认入口为 ARM 指令，`ORIGIN` 4 字节对齐 |
| SEV 无效 | CPU1 已不在 WFE（被调试器提前跑） | 按 AR#53828 复位 CPU1 回 WFE，或调整 Debug 使 CPU1 停在复位 | 
| CPU1 HardFault | CPU1 重复初始化 SCU/MMU | CPU1 BSP 开 `USE_AMP`；精简 CPU1 init |
| 打印乱码抢 UART | 两核同打 UART0 无锁 | 临时：CPU1 改打 UART1；或加自旋锁；或 CPU1 只亮灯 |
| 重启后再拉失败 | 二次拉起 | AR#53828 + XAPP1079 |

---

## 8. SD 卡启动（主路径）

完整逐步说明见：**[`AMP_SD_BOOT_SDK_2017_4.md`](./AMP_SD_BOOT_SDK_2017_4.md)**

摘要：

1. 建标准 **Zynq FSBL**（2017.4 一般已支持多 ELF，通常不用旧版 dummy `cpu1_bootvec.bin`）
2. `Create Boot Image` 顺序：`amp_fsbl.elf` →（可选 bit）→ `app_cpu0.elf` → `app_cpu1.elf`
3. 生成 **`BOOT.bin`** 放到 SD 根目录，拨码 **SD 启动**
4. FSBL 只跳 CPU0；CPU0 应用内再 `0xFFFFFFF0` + `SEV` 拉 CPU1

---

## 9. （进阶）SharedIPC 心跳

最小拉核成功后：

1. 在 DDR 选一块 **Non-cacheable** 共享区（推荐；避免 OCM 与 `0xFFFFFE00–0xFFFFFFF0` 冲突）
2. CPU0 写 magic → 拉 CPU1 → 等 `heartbeat_cpu1`
3. 两边各建 `tIpcRx*`，用 **SGI** 做门铃（`XScuGic_SoftwareIntr`）
4. **禁止**跨核直接操作对方 FreeRTOS Queue

细节见主设计文档第 5–8 章。

---

## 10. 建议的检查清单（路线 A 完成定义）

- [ ] `app_cpu0` / `app_cpu1` 链接区间不重叠（看 `.map`）
- [ ] `CPU1_ENTRY` 与 CPU1 map 入口一致
- [ ] JTAG 下双核串口/LED 均证明在跑
- [ ] 复位再跑可重复（或已按 AR#53828 处理二次拉起）
- [ ] （可选）IPC magic/heartbeat 通

---

## 11. 做完路线 A 之后

| 你的目标 | 下一步 |
|----------|--------|
| 业务双核分区 | 按设计文档 4.3 把控制任务放 CPU1、管理放 CPU0 |
| 统一任务模型 / 负载均衡 | 再评估 SMP（见 `smp_lab/SDK_2017_4.md`），2017.4 上成本高 |
| 量产启动 | 完成第 8 节 SD/QSPI `BOOT.bin` |

---

## 参考

- UG585 *Starting Code on CPU 1*
- XAPP1079 Simple AMP bare-metal both cores
- XAPP1078 Linux + bare-metal AMP
- AR#53828 CPU1 软件复位后状态 / 回 WFE
- 主设计：`docs/ZYNQ7000_FREERTOS_DUAL_CORE_DESIGN.md`
