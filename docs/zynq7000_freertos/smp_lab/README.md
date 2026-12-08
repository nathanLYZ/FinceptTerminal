# Zynq-7000 FreeRTOS SMP 试验仓 · S1

**目标（S1）：** 单 ELF、双核都进入 FreeRTOS 调度，串口周期性打印 `core id`。

对应设计文档第 9.10 节。量产仍走 AMP；本目录服务 **统一任务模型 / 负载均衡试验**。

## 重要：若你是 Vivado / SDK **2017.4**

先读 **[`SDK_2017_4.md`](./SDK_2017_4.md)**。

- 软件 IDE 是 **Xilinx SDK 2017.4**（不是 Vitis）
- 自带 BSP 多为 **FreeRTOS 9.0.1（`freertos901_xilinx`），无 SMP**
- **不能**在默认 BSP 上只开 `configNUMBER_OF_CORES` 就当 SMP
- **2017.4 上建议先做 AMP 双核**；SMP 需手动换新 Kernel + 自备 SMP port

## 当前状态

本树是 **源码骨架**，不是开箱可烧录的 2017.4 工程：

- 已给出：SMP 配置项、CPU0/CPU1 启动骨架、亲和示例、检查清单
- 待接入：SDK 2017.4 的 `xil_*` / `xscugic` / `xscutimer`，以及 **SMP 版 CA9 port**

## 目录

```
smp_lab/
  README.md
  SDK_2017_4.md          ← 2017.4 工具链说明（必读）
  CHECKLIST_S1.md
  include/...
  src/...
```

## 在 SDK 2017.4 上的两种用法

### A. 先 AMP（推荐立刻做）

**直接 SD 启动：** [`../AMP_SD_BOOT_SDK_2017_4.md`](../AMP_SD_BOOT_SDK_2017_4.md)  
总步骤：[`../AMP_SDK_2017_4_STEPS.md`](../AMP_SDK_2017_4_STEPS.md)  
**不依赖本目录 SMP 骨架。**

### B. 坚持 SMP（本目录）

1. SDK Application 绑在 **`ps7_cortexa9_0`**，单一 ELF。
2. 手动替换为带 SMP 的 FreeRTOS Kernel（远新于 9.0.1）+ Zynq SMP port。
3. 加入本目录 `include/`、`src/`；实现 `board_smp_stub.c` 中 TODO（2017.4 驱动 API）。
4. 通过 `CHECKLIST_S1.md` 后再烧板。

期望日志：

```
[S1] boot CPU0
[S1] release CPU1
[S1] CPU1 online
[probe0] core=0
[probe1] core=1
```

## 实验开关

| 宏 | 含义 |
|----|------|
| `SMP_LAB_LB_MODE 0` | LB-0：探针钉核（S1 默认） |
| `SMP_LAB_LB_MODE 1` | LB-1：工人可漂移（S1 通过后再开） |

## 下一步（按你的 2017.4）

1. 确认 SDK 里 FreeRTOS BSP 名称（多为 `freertos901_xilinx`）
2. **优先 AMP 双核最小工程**（CPU0 UART + 拉起 CPU1 blink）
3. 若必须 SMP：按 `SDK_2017_4.md` 路线 B 做 Kernel/port 移植专项
