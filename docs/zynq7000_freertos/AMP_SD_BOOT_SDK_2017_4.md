# 路线 A（SD 卡启动优先）：SDK 2017.4 FreeRTOS AMP 双核

目标：**上电从 SD 卡启动**，FSBL 把两个 ELF 装进 DDR，CPU0 再 `0xFFFFFFF0` + `SEV` 拉起 CPU1，双核 FreeRTOS 都跑起来。

工具链：**Vivado 2017.4 + Xilinx SDK 2017.4**，`freertos901_xilinx`。

---

## 总流程（你要做的事）

```
Vivado 导出 HDF/bit
    → SDK 建硬件平台
    → 建 FSBL + app_cpu0 + app_cpu1
    → 改两套 lscript（DDR 不重叠）
    → CPU0 里写拉核代码
    → Create Boot Image → BOOT.BIN
    → 拷到 SD 卡根目录
    → 板卡拨码切 SD 启动 → 上电
```

---

## 1. Vivado 准备

1. 打开 2017.4 硬件工程，PS 配好 **UART、DDR、SDIO**（SD 启动必须使能 SD 控制器）。
2. `Generate Bitstream`（有 PL 逻辑就做；纯 PS 也可按你工程习惯）。
3. `File → Export → Export Hardware...`，勾选 **Include bitstream**（有 bit 就勾）。
4. `File → Launch SDK`。

---

## 2. SDK：三个软件工程

| 工程名 | Processor | OS / Template | 作用 |
|--------|-----------|---------------|------|
| `amp_hw` | — | Hardware Platform | HDF |
| `amp_fsbl` | `ps7_cortexa9_0` | **Zynq FSBL** | 读 SD、装 bit/ELF |
| `app_cpu0` | `ps7_cortexa9_0` | `freertos901_xilinx` | 主核应用 + 拉 CPU1 |
| `app_cpu1` | `ps7_cortexa9_1` | `freertos901_xilinx` | 从核应用 |

### 2.1 建 FSBL

1. `File → New → Application Project` → `amp_fsbl`
2. Processor：`ps7_cortexa9_0`
3. Template：选 **Zynq FSBL**（SDK 2017.4 标准 FSBL 已支持加载多个 ELF，一般**不必**再找老的 “FSBL for AMP”）
4. Build，得到 `amp_fsbl.elf`

### 2.2 建 app_cpu0 / app_cpu1

1. `app_cpu0`：`ps7_cortexa9_0` + `freertos901_xilinx` + Empty Application  
2. `app_cpu1`：`ps7_cortexa9_1` + `freertos901_xilinx` + Empty Application  
3. CPU1 的 BSP 若有 **`USE_AMP`**，打开（避免二次初始化 SCU）

---

## 3. 链接地址（SD 启动成败关键）

两镜像必须落在 **DDR 不重叠** 区间，且与 FSBL/OCM 不冲突。

**推荐示例（可按板卡 DDR 改）：**

| 镜像 | ORIGIN（示例） | LENGTH（示例） |
|------|----------------|----------------|
| CPU0 | `0x00100000` | `16MB`（`0x01000000`） |
| CPU1 | `0x01100000` | `16MB` |

改文件：

- `app_cpu0/src/lscript.ld` → `ORIGIN = 0x00100000`
- `app_cpu1/src/lscript.ld` → `ORIGIN = 0x01100000`

Build 后打开 `app_cpu1/Debug/app_cpu1.map`（或 `.elf` 入口），确认入口地址就是 **`0x01100000`**（或你设的 ORIGIN）。  
CPU0 代码里的 `CPU1_ENTRY` **必须等于这个入口**。

---

## 4. 应用代码（SD 启动最小版）

### 4.1 `app_cpu1` — 只负责证明自己活着

```c
#include "FreeRTOS.h"
#include "task.h"
#include "xil_printf.h"

static void prvTask(void *p)
{
    (void)p;
    for (;;) {
        xil_printf("[CPU1] alive\r\n");
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

int main(void)
{
    /* 勿再做整片危险重初始化；依赖 FSBL 已完成的 DDR/基本 PS 配置 */
    xTaskCreate(prvTask, "c1", 256, NULL, 2, NULL);
    vTaskStartScheduler();
    for (;;) { }
}
```

### 4.2 `app_cpu0` — FSBL 跳进来后拉起 CPU1

```c
#include "FreeRTOS.h"
#include "task.h"
#include "xil_printf.h"
#include "xil_io.h"

#define CPU1_START_ADR  0xFFFFFFF0U
#define CPU1_ENTRY      0x01100000U  /* = app_cpu1 lscript ORIGIN / 入口 */

static void Boot_StartCpu1(void)
{
    Xil_Out32(CPU1_START_ADR, CPU1_ENTRY); /* 先写入口 */
    dsb();
    sev();                                 /* 再发事件；不是 SGI */
}

static void prvTask(void *p)
{
    (void)p;
    for (;;) {
        xil_printf("[CPU0] alive\r\n");
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

int main(void)
{
    xil_printf("[CPU0] FSBL handed off, starting CPU1 @ 0x%08x\r\n",
               (unsigned)CPU1_ENTRY);
    Boot_StartCpu1();

    xTaskCreate(prvTask, "c0", 256, NULL, 2, NULL);
    vTaskStartScheduler();
    for (;;) { }
}
```

**上电后实际顺序：**

1. BootROM（CPU1 进 WFE）  
2. FSBL（CPU0）：初始化 DDR、（可选）下 bit、把 `app_cpu0.elf` / `app_cpu1.elf` 拷到各自 VMA  
3. FSBL **跳到 CPU0 应用入口**（不会自动跑 CPU1 应用）  
4. CPU0 `main`：写 `0xFFFFFFF0` + `SEV`  
5. CPU1 从 WFE 醒来，跳到 `CPU1_ENTRY` 跑 FreeRTOS  

---

## 5. 制作 `BOOT.BIN`（SD 核心步骤）

### 5.1 用 SDK GUI（推荐）

1. 三个工程都 **Build** 成功。  
2. 菜单：`Xilinx Tools → Create Boot Image`  
3. Architecture：`Zynq`  
4. Output：例如 `.../bootgen/BOOT.bin`（**文件名必须是 `BOOT.bin`**，大小写按文件系统；FAT 上常用 `BOOT.BIN`）  
5. **Partitions / Image 列表按顺序添加：**

| 顺序 | File | Partition type | 说明 |
|------|------|----------------|------|
| 1 | `amp_fsbl.elf` | bootloader | 必须第一 |
| 2 | `*.bit`（若有） | datafile / bitstream | 有 PL 就加 |
| 3 | `app_cpu0.elf` | datafile | FSBL 会装到其 ELF 加载地址，并作为启动应用 |
| 4 | `app_cpu1.elf` | datafile | 只加载到 DDR，**不**被 FSBL 直接执行 |

6. Create Image → 生成 `BOOT.bin`

> SDK 2017.4 的标准 Zynq FSBL 支持多 ELF。一般 **不需要** XAPP1079 早期的 `cpu1_bootvec.bin`（load@`0xFFFFFFF0`）技巧。若你发现 FSBL 只加载了一个 ELF，再考虑加 marker 或对照该板 BSP 的 FSBL 源码。

### 5.2 用 `.bif` + bootgen（可复现）

在任意目录建 `amp_sd.bif`（路径改成你的）：

```bif
the_ROM_image:
{
  [bootloader] amp_fsbl.elf
  system.bit
  app_cpu0.elf
  app_cpu1.elf
}
```

无 bit 时删掉 `system.bit` 那一行。

SDK 里 `Xilinx Tools → Launch Shell`，然后：

```bash
bootgen -image amp_sd.bif -o i BOOT.bin -w on
```

---

## 6. 准备 SD 卡并启动

1. SD 卡格式：**FAT32**（常见；容量按板卡要求，很多板用 ≤32GB 更省事）  
2. 只把 **`BOOT.bin` / `BOOT.BIN`** 放到 **根目录**（不要塞进子文件夹）  
3. 板卡 **Boot Mode = SD**（拨码/跳线，查你的板卡手册）：
   - 常见 ZC702：Boot mode 拨到 SD  
   - 自制板：核对 `BOOT_MODE` 引脚接法  
4. 插卡上电，串口 **115200 8N1** 看输出  

**成功应类似：**

```text
[CPU0] FSBL handed off, starting CPU1 @ 0x01100000
[CPU0] alive
[CPU1] alive
...
```

---

## 7. SD 启动专用排障

| 现象 | 原因 | 处理 |
|------|------|------|
| 完全无打印 | 非 SD 启动 / 无 BOOT.bin / FSBL 失败 | 查拨码、文件名、UART、FSBL 是否启用 SD |
| 只有 FSBL banner，无应用 | bit/ELF 分区顺序错或 CPU0 ELF 坏 | 重做 Boot Image；确认 FSBL 在第一 |
| 只有 CPU0 | CPU1 ELF 未进 BOOT 或装错地址 | bif 是否含 `app_cpu1.elf`；lscript ORIGIN；`CPU1_ENTRY` |
| CPU0 起来立刻挂 | 拉核入口错 | map 核对入口；先临时注释 `Boot_StartCpu1` 验证 CPU0 |
| 换卡/冷启偶发失败 | 二次拉起/残留 | 冷启应走 BootROM WFE；查供电与 SD 接触 |
| 两核打印乱码 | 抢 UART0 | CPU1 改 LED，或 UART1，或加锁 |

调试技巧：

- 先做 **只含 FSBL + app_cpu0** 的 `BOOT.bin`，确认 SD 启动链路  
- 再加入 `app_cpu1.elf` 与拉核代码  

---

## 8. 验收清单（SD AMP）

- [ ] `amp_fsbl` / `app_cpu0` / `app_cpu1` 均编译通过  
- [ ] 两 `lscript.ld` 区间不重叠；`CPU1_ENTRY` = CPU1 入口  
- [ ] `BOOT.bin` 分区顺序：FSBL → (bit) → cpu0 → cpu1  
- [ ] SD 根目录仅需该 boot 文件；拨码为 SD  
- [ ] 冷启动后双核周期性输出  
- [ ] 断电再上电可重复  

---

## 9. 之后可加的

1. SharedIPC + SGI 心跳（主设计文档第 5–8 章）  
2. 任务分区：控制@CPU1，管理@CPU0  
3. 再评估是否值得上 SMP（2017.4 成本高，见 `smp_lab/SDK_2017_4.md`）  
4. 量产改 **QSPI Flash 启动**（同一 `BOOT.bin`，烧 Flash + 拨码）：见 [`AMP_QSPI_BOOT_SDK_2017_4.md`](./AMP_QSPI_BOOT_SDK_2017_4.md)

---

## 参考

- UG585 *Starting Code on CPU 1*  
- XAPP1079（AMP；早期 FSBL 多文件技巧；2017.4 标准 FSBL 已多 ELF）  
- 总步骤（含 JTAG 备选）：`AMP_SDK_2017_4_STEPS.md`  
- QSPI Flash 启动：`AMP_QSPI_BOOT_SDK_2017_4.md`  
- 主设计：`../ZYNQ7000_FREERTOS_DUAL_CORE_DESIGN.md`
