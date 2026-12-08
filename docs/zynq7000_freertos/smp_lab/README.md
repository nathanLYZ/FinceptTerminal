# Zynq-7000 FreeRTOS SMP 试验仓 · S1

**目标（S1）：** 单 ELF、双核都进入 FreeRTOS 调度，串口周期性打印 `core id`（idle 或探针任务）。

对应设计文档第 9.10 节里程碑 **S1**。量产仍走 AMP；本目录只服务 **统一任务模型 / 负载均衡试验**。

## 当前状态

本树是 **可对接 Vitis/BSP 的源码骨架**，不是完整可烧录工程：

- 已给出：`FreeRTOSConfig` SMP 项、CPU0/CPU1 启动骨架、亲和示例、port 检查清单
- 待你接入：真实 Zynq BSP、`Xil_*` / `XScuGic`、以及 **SMP 改造后的 CA9 port**（IPI / 自旋锁 / secondary start）

## 目录

```
smp_lab/
  README.md
  CHECKLIST_S1.md
  include/FreeRTOSConfig.h
  include/board_smp.h
  include/app_tasks.h
  src/main.c
  src/secondary_core.c
  src/board_smp_stub.c
  src/app_tasks.c
```

## 接入步骤（板级）

1. 用 Vitis 建 Zynq FreeRTOS 工程（或已有单核工程），换成带 SMP 的 FreeRTOS Kernel。
2. 用社区/自研 **Zynq SMP port** 替换单核 `port.c` / `portmacro.h`（必须过 `CHECKLIST_S1.md`）。
3. 把本目录 `include/`、`src/` 加入工程；删除冲突的旧 `main`。
4. 链接脚本保持 **单一镜像**；确认 DDR 为 Normal Shareable，SCU 开启。
5. 烧录后期望 UART 类似：
   ```
   [S1] boot CPU0
   [S1] release CPU1
   [S1] CPU1 online
   [probe] core=0
   [probe] core=1
   ```

## 实验开关

`app_tasks.c` 中：

| 宏 | 含义 |
|----|------|
| `SMP_LAB_LB_MODE 0` | LB-0：探针任务钉在各自核（对照） |
| `SMP_LAB_LB_MODE 1` | LB-1：工人可在两核漂移（S3 再用） |

S1 请保持 `SMP_LAB_LB_MODE 0`。

## 下一步

- **S1 完成标准：** 双核持续打印不同 `core id`，12h 无复位。
- **S2：** 跨核 Queue soak（见设计文档 9.10）。
- **S3：** LB-0 / LB-1 指标表。
