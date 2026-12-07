# Zynq-7000 双核 FreeRTOS 任务亲和详细设计文档

| 项目 | 内容 |
|------|------|
| 文档版本 | 1.5 |
| 目标平台 | Xilinx/AMD Zynq-7000（双核 Cortex-A9） |
| RTOS | FreeRTOS（Kernel + 可选 SMP / OpenAMP） |
| 文档类型 | 详细设计（HLD + LLD） |
| 状态 | 设计基线（硬件事实已对照官方资料抽查；板级参数为 TBD） |
| Word 版 | [`docs/zynq7000_freertos/Zynq7000_FreeRTOS_Dual_Core_Design.docx`](./zynq7000_freertos/Zynq7000_FreeRTOS_Dual_Core_Design.docx)（含 8 张示意图） |
| 可信度说明 | 见 [附录 D](#附录-d准确性说明与参考文献) |

---

## 1. 文档目的与范围

### 1.1 目的

在 Zynq-7000 的双核 ARM Cortex-A9（CPU0 / CPU1）上运行 FreeRTOS，并将不同实时任务**明确绑定到指定核**执行，保证：

- 任务执行隔离与可预测性（亲和性 / 核专属）
- 核间通信可靠、延迟可控
- Cache / 内存一致性正确
- 中断按核路由，避免抖动串扰
- 可调试、可测试、可量产落地

### 1.2 范围

**包含：**

- AMP / SMP 架构选型与推荐方案
- 启动链路、内存布局、GIC 中断分配
- 任务到核的分配策略与 API 设计
- 核间 IPC（共享内存 + 软件触发中断 / OpenAMP）
- Cache 一致性与临界区规则
- 关键级接口、启动流程、测试与风险

**不包含：**

- PL 侧 HDL 详细设计（仅约定 AXI / IRQ 接口）
- 具体业务算法实现
- 板级 BSP 完整移植手册（给出关键钩子与检查项）

### 1.3 术语

| 术语 | 含义 |
|------|------|
| PS | Processing System（双 Cortex-A9 + 外设） |
| PL | Programmable Logic（FPGA 逻辑） |
| AMP | Asymmetric Multi-Processing，每核独立 OS/镜像 |
| SMP | Symmetric Multi-Processing，单内核跨多核调度 |
| Affinity | 任务绑定到指定 CPU 集合 |
| SCU | Snoop Control Unit，A9 硬件一致性单元 |
| GIC | Generic Interrupt Controller（Zynq-7000 为 Cortex-A9 MPCore 内集成的 GIC，属 GICv1 编程模型；**不是** GIC-400） |
| OpenAMP | 开源 AMP 框架（RPMsg / remoteproc 风格） |
| OCM | On-Chip Memory（256 KB） |
| FSBL | First Stage Boot Loader |

---

## 2. 需求与约束

### 2.1 功能需求

| ID | 需求 | 优先级 |
|----|------|--------|
| FR-01 | 支持双核同时运行 FreeRTOS 任务 | 必须 |
| FR-02 | 可将指定任务固定到 CPU0 或 CPU1 | 必须 |
| FR-03 | 核间可传递消息/共享缓冲区，有通知机制 | 必须 |
| FR-04 | 外设中断可绑定到指定核处理 | 必须 |
| FR-05 | 启动后 CPU1 可被 CPU0 可控地拉起 | 必须 |
| FR-06 | 提供核亲和配置表（编译期或运行期） | 应当 |
| FR-07 | 关键任务可用周期统计 / 运行核号查询 | 应当 |

### 2.2 非功能需求

| ID | 需求 | 目标 |
|----|------|------|
| NFR-01 | 硬实时任务抖动 | 绑定核后周期抖动可控（板级标定） |
| NFR-02 | 核间通知延迟 | 典型 < 数十 µs（共享内存 + SGI） |
| NFR-03 | 内存隔离 | AMP：镜像与堆互不覆盖；共享区显式声明 |
| NFR-04 | 安全启动可选 | FSBL 验签后加载（若产品要求） |

### 2.3 硬件约束

- Zynq-7000 PS：2× Cortex-A9（可至 667/766/866 MHz，视器件）
- 每核私有：L1 I/D Cache；共享：L2（可选开启）、SCU、DDR、OCM
- 中断：SPI / PPI / SGI；CPU 目标掩码决定路由核
- CPU1 默认由 CPU0 通过 `0xFFFFFFF0` 启动向量 + SEV 唤醒（Xilinx 启动约定）

---

## 3. 总体架构选型

### 3.1 两种可行路线

```
┌──────────────────────── AMP（推荐基线）────────────────────────┐
│  CPU0: FreeRTOS Image A          CPU1: FreeRTOS Image B       │
│  独立调度器 / 独立堆               独立调度器 / 独立堆            │
│  任务集 A（亲和=本核）             任务集 B（亲和=本核）          │
│                         ▲                                     │
│                         │ 共享内存 + SGI / OpenAMP RPMsg       │
└───────────────────────────────────────────────────────────────┘

┌──────────────────────── SMP（可选增强）────────────────────────┐
│              单一 FreeRTOS SMP 内核（双核）                     │
│   TaskX affinity=CPU0     TaskY affinity=CPU1                 │
│   vTaskCoreAffinitySet() / 创建时指定 core mask                 │
└───────────────────────────────────────────────────────────────┘
```

### 3.2 对比与决策

| 维度 | AMP | SMP |
|------|-----|-----|
| Zynq 生态成熟度 | 高（Xilinx 示例多） | 中（需 SMP 端口与充分验证） |
| “任务到不同核”语义 | 自然：任务只在本镜像创建 | 显式 affinity API |
| 故障隔离 | 较强（独立镜像/堆；但共享 DDR/总线异常仍可能互相影响） | 弱（共享内核状态） |
| 资源开销 | 双份内核 + 双堆 | 单内核，开销更小 |
| IPC | 必须显式设计 | 可用队列/信号量（跨核需 SMP 安全） |
| 推荐场景 | 工业控制、确定性强、量产稳妥 | 负载均衡、统一任务模型 |

**本设计默认采用 AMP 作为主方案**，同时在附录给出 SMP 亲和实现要点，便于后续演进。

**决策理由：**

1. Zynq FreeRTOS 官方/参考工程长期以单核镜像为主，AMP + OpenAMP 路径最稳。
2. “不同任务分配到不同核”在 AMP 下通过**任务归属镜像**实现，语义清晰、认证友好。
3. 可通过共享内存协议把“逻辑上的一个系统”粘合起来，不影响实时边界。

---

## 4. 系统架构设计

### 4.1 逻辑视图（AMP）

```
                 ┌──────────────────────────────────────┐
                 │              应用层                   │
                 │  MgmtTasks(CPU0) │  Ctrl/Acq(CPU1)   │
                 └────────┬─────────┴─────────┬─────────┘
                          │                   │
                 ┌────────▼─────────┐ ┌───────▼─────────┐
                 │ FreeRTOS @ CPU0  │ │ FreeRTOS @ CPU1 │
                 │ 调度 / 队列 / 堆  │ │ 调度 / 队列 / 堆  │
                 └────────┬─────────┘ └───────┬─────────┘
                          │   IPC Stub        │
                          └─────────┬─────────┘
                                    │
                 ┌──────────────────▼──────────────────┐
                 │ Shared Memory Region + Mailbox/SGI  │
                 │ (OCM 或 DDR Non-cache / 受管 cache)  │
                 └──────────────────┬──────────────────┘
                                    │
                 ┌──────────────────▼──────────────────┐
                 │ PS 外设 / GIC / PL AXI-IRQ / DMA     │
                 └─────────────────────────────────────┘
```

### 4.2 任务到核的分配原则

| 任务类型 | 建议核 | 原因 |
|----------|--------|------|
| 系统管理、日志、网络、文件系统、UI 代理 | CPU0 | 靠近启动核与复杂外设驱动 |
| 高速采样、电机/闭环控制、确定性周期任务 | CPU1 | 减少与管理任务抢占冲突 |
| PL DMA 完成回调密集任务 | 与 DMA IRQ 同核 | 降低跨核中断迁移成本 |
| 低频监控 | 任一核，优先 CPU0 | 不占用控制核预算 |

**硬规则：**

1. 同一共享资源的主要访问者尽量同核；跨核访问必须走 IPC 或受管共享区。
2. 硬实时任务禁止与同核上不可界优先级的阻塞 I/O 混跑（或提高实时任务优先级并限时）。
3. 中断服务程序（ISR）只做最小工作，重活投递到**同核**任务。

### 4.3 示例任务亲和表

| 任务名 | 核 | 优先级 | 周期 | 栈 | 说明 |
|--------|----|--------|------|-----|------|
| `tBootMgr` | CPU0 | 4 | — | 1 KB | 等 CPU1 心跳、使能跨核业务、健康检查（拉核在 main） |
| `tNetSvc` | CPU0 | 3 | 事件 | 4 KB | lwIP / 通信 |
| `tLogger` | CPU0 | 2 | 100 ms | 2 KB | 日志落盘/串口 |
| `tIpcRx0` | CPU0 | 5 | 事件 | 2 KB | 收 CPU1 消息 |
| `tCtrlLoop` | CPU1 | 6 | 1 ms | 2 KB | 控制闭环 |
| `tAdcProc` | CPU1 | 5 | 事件 | 2 KB | 采样处理 |
| `tIpcRx1` | CPU1 | 5 | 事件 | 2 KB | 收 CPU0 消息 |
| `tWatchdogPet` | CPU1 | 7 | 10 ms | 1 KB | 喂狗（示例） |

> 优先级数值按 FreeRTOS 约定：数字越大优先级越高（若使用 `configMAX_PRIORITIES` 标准配置）。

---

## 5. 内存与链接设计

### 5.1 推荐地址划分（**TBD / 板级配置模板**）

> **重要：** 下表地址与大小仅为便于讨论的**示例模板**，不是某块具体开发板的实测映射。落地前必须按板卡 DDR 容量、FSBL、链接脚本、MMU 表、Vivado Address Editor 重新填写，并在 CI 中检查双镜像区间不相交。

| 区域 | 基址（示例 · TBD） | 大小（示例 · TBD） | 属性 | 归属 |
|------|--------------------|--------------------|------|------|
| CPU0 代码/数据/堆/栈 | `0x00100000` | 64 MB | Cacheable | CPU0 |
| CPU1 代码/数据/堆/栈 | `0x04100000` | 64 MB | Cacheable | CPU1 |
| 共享 IPC 区 | DDR 某段（推荐）或 OCM（见下注意） | DDR：TBD；单段 OCM≤64 KB | 见下 | 双核 |
| CPU1 启动向量约定 | `0xFFFFFFF0`（官方约定，非 TBD） | 4 B | 启动协议 | BootROM/CPU0 |
| BootROM CPU1 WFE 区 | `0xFFFFFE00`～`0xFFFFFFF0`（官方保留） | — | 启动 | Boot |
| 其它保留 | 按启动方案 | TBD | — | Boot / 其它 |

**非 TBD（硬件/协议约定，见 UG585）：** CPU1 唤醒前须向 `0xFFFFFFF0` 写入入口地址，再执行 `SEV`；`0xFFFFFE00`～`0xFFFFFFF0` 在第二核成功启动前属保留区。

**OCM 使用注意（易错点）：**
- OCM 共 **256 KB**，可按 4×64 KB 映射到低端或高端（高端整段为 `0xFFFC0000`～`0xFFFFFFFF`）。
- 仅把最高 64 KB 映到 `0xFFFF0000` 时，该窗口与 Boot 保留区 **`0xFFFFFE00`～`0xFFFFFFF0` 重叠**。若 IPC 放在该窗口，缓冲区必须避开保留区（例如只用到 `0xFFFFFDFF` 以下），且启动完成前不得破坏 WFE 桩与 `0xFFFFFFF0`。
- 因此 **IPC 默认更推荐放在 DDR Non-cacheable 区**；OCM 仅作小而快的控制消息时需显式避让保留地址。

### 5.2 共享区 Cache 策略（三选一）

| 策略 | 做法 | 适用 |
|------|------|------|
| A. Non-cacheable 共享区 | MMU 将 IPC 区标为 Device/Strongly-ordered 或 Non-cacheable | 实现简单，延迟略高 |
| B. Cacheable + 软件维护 | 读写前后 `Xil_DCacheFlush/InvalidateRange` | 吞吐要求高 |
| C. OCM + 明确映射 | 小消息走 OCM，大数据走 DDR+DMA | 控制面/数据面分离 |

**本设计默认：策略 A（小控制消息）+ 大数据走 DMA/PL。**

### 5.3 共享内存布局

```
SharedIPC (示例布局，偏移相对 IPC 基址；基址优先选 DDR)
├── [0x0000] Magic / Version / Heartbeat（全局头，非 RingCtrl）
├── [0x0040] CPU0→CPU1 环形队列控制块
├── [0x0080] CPU1→CPU0 环形队列控制块
├── [0x0100] CPU0→CPU1 数据槽位池
├── [0x2100] CPU1→CPU0 数据槽位池
├── [0x4100] 状态位图 / 错误码
└── [对齐填充]
```

环形控制块字段（建议；**不含**全局 Magic，Magic 在 SharedIPC 头）：

```c
typedef struct {
    volatile uint32_t write_idx;  /* 只由生产者写 */
    volatile uint32_t read_idx;   /* 只由消费者写 */
    volatile uint32_t elem_size;
    volatile uint32_t capacity;
    volatile uint32_t drop_cnt;
    volatile uint32_t seq;
} IpcRingCtrl;

/* 全局头示例 */
typedef struct {
    volatile uint32_t magic;      /* e.g. 0xA5F00001 */
    volatile uint32_t version;
    volatile uint32_t heartbeat_cpu0;
    volatile uint32_t heartbeat_cpu1;
} IpcSharedHdr;
```

**单写单读环形队列**：每个方向一个生产者核、一个消费者核，避免原子复杂性。

---

## 6. 启动与核拉起流程

### 6.1 启动序列

对照 **UG585 *Starting Code on CPU 1***：BootROM 将 CPU1 置于 **WFE**；CPU0 必须**先**把入口地址写入 `0xFFFFFFF0`，**再**执行 **SEV**（这是事件唤醒，**不是** GIC 软件中断 SGI）。入口须为 **32-bit（4 字节）对齐** 的 **ARM-32** 指令地址（**不是** 32 字节对齐）。

```
Power On
  → BootROM
       · CPU0 继续启动链
       · CPU1 进入 WFE（保留区 0xFFFFFE00～0xFFFFFFF0 一带）
  → FSBL（在 CPU0 上：初始化 DDR / 必要 MMU，加载 CPU0+CPU1 镜像）
  → FSBL 跳转到 CPU0 应用（FreeRTOS Image A 的 main，此时调度器未启动）
       1) 硬件初始化（UART、GIC 基础、定时器等）
       2) 清零/初始化 SharedIPC，写入 Magic / Version
          （须在唤醒 CPU1 之前完成，保证对端一启动就能看到）
       3) ① 唤醒：写 CPU1 入口 → 0xFFFFFFF0，DSB，SEV
       4) 创建本核任务（含 tBootMgr、IPC 接收等）
       5) vTaskStartScheduler()
       6) tBootMgr 等待 heartbeat_cpu1，再使能跨核业务流量
  → CPU1（被 SEV 唤醒后）
       1) 读取 0xFFFFFFF0，跳转到约定入口（Image B）
       2) 本核 MMU / Cache / GIC 目标配置
       3) 等待 SharedIPC.magic（带超时），成功后写 heartbeat_cpu1
       4) 创建本核任务
       5) vTaskStartScheduler()
```

> **与旧版示意图的差异：** 心跳确认放在 **调度器启动之后** 由 `tBootMgr` 完成，而不是在 `vTaskStartScheduler()` 之前阻塞 main。这样与第 4.3 节任务表、§6.3 一致。若项目坚持“main 里轮询心跳再 start scheduler”，也可行，但需改任务职责说明。

### 6.2 CPU1 唤醒伪代码（CPU0 侧）

```c
#define CPU1_START_ADDR   0xFFFFFFF0U
#define CPU1_ENTRY        0x04100000U   /* TBD：与链接脚本 / FSBL 一致 */

void Boot_StartCpu1(void)
{
    /* 确保 CPU1 镜像已在 DDR 就位（通常由 FSBL 加载） */
    Xil_Out32(CPU1_START_ADDR, CPU1_ENTRY); /* 必须先写入口 */
    dsb();
    sev();   /* 再发事件；勿与 SGI 混淆 */
}
```

若 CPU1 已不在 BootROM WFE（例如曾被拉起），仅 SEV 可能无效，需按 **AR#53828 / XAPP1079** 复位 CPU1 并恢复 WFE 桩后再走上述两步。

### 6.3 就绪握手

1. CPU0 在唤醒 CPU1 **之前**写 `SharedIPC.magic = IPC_MAGIC`，`version = IPC_VER`（可见性前置条件）。
2. CPU1 启动后轮询 magic（带超时），成功后写 `heartbeat_cpu1`。
3. CPU0 的 `tBootMgr`（调度器已运行）确认心跳后再使能跨核业务流量。

图 5 中：**① 唤醒** = `0xFFFFFFF0` + `SEV`；**② 握手** = Magic/Heartbeat 共享内存协议（与 SGI 门铃是不同阶段的机制）。
---

## 7. 中断与核绑定

### 7.1 GIC 目标配置

每个 SPI 中断可设置 CPU target mask：

- `0x01` → 仅 CPU0
- `0x02` → 仅 CPU1
- `0x03` → 双核（一般不推荐给实时外设）

**原则：** 外设 IRQ 绑到负责该外设任务的核。

| 中断源 | Target | 处理核 |
|--------|--------|--------|
| CPU 私有定时器（IRQ ID 29，**推荐** AMP tick） | PPI（每核各有一个） | 本核 SysTick |
| Global Timer（IRQ ID 27） | PPI 投递到各 CPU，但计数器硬件共享 | 可用，双核需协调；官方 Zynq FreeRTOS demo 多用私有定时器 |
| TTC（若用作 tick 或外设定时） | SPI（需设 CPU target） | 绑定到使用它的核 |
| 以太网 | CPU0（SPI target `0x01`） | CPU0 |
| UART0 控制台 | CPU0 | CPU0 |
| PL IRQ_F2P[0] 采样完成 | CPU1 | CPU1 |
| SGI 0–15（IPC 门铃，文中示例 #15） | 写 ICDSGIR 时指定对端 | 对端 `tIpcRx*` |

### 7.2 核间门铃（SGI）

使用 Software Generated Interrupt 通知对端：

```c
/* 向 CPU1 发 SGI#15（示例；落地前确认未被 BSP/其它模块占用） */
void Ipc_RingDoorbellToCpu1(void)
{
    /*
     * ICDSGIR / GICD_SGIR:
     *  [3:0]   SGIINTID = 15
     *  [23:16] CPUTargetList = 0x02 → CPU1
     *  [25:24] TargetListFilter = 0b00 → 使用 CPUTargetList
     * 实际工程优先用 XScuGic_SoftwareIntr() 等 BSP API，避免手写地址。
     */
    Xil_Out32(GIC_ICDSGIR, (15U) | (0x2U << 16));
}
```

ISR 中：按 GIC 流程应答/结束中断（读 ICCIAR、写 ICCEOIR 等，或走 BSP 包装）→ `xSemaphoreGiveFromISR` / `vTaskNotifyGiveFromISR` → 任务读环形队列。

### 7.3 FreeRTOS 节拍

- AMP：**每核各自** tick 源，互不共享调度器。优先 **CPU 私有定时器**（与 FreeRTOS Zynq demo 一致）；也可用独立 TTC 通道。慎用单一 Global Timer 同时服务双核。
- `configTICK_RATE_HZ` 两镜像建议一致（如 1000），便于时间对齐与日志。

---

## 8. 软件模块详细设计

### 8.1 模块分解

| 模块 | 位置 | 职责 |
|------|------|------|
| `boot_cpu0` / `boot_cpu1` | 各镜像 | 启动、握手、拉核 |
| `board_init` | 各镜像 | 时钟、UART、Cache、MMU |
| `gic_route` | 各镜像 | 中断优先级与 CPU target |
| `ipc_shm` | 双核共用头文件 | 环形队列、协议、门铃 |
| `task_table` | 各镜像 | 本核任务创建表 |
| `affinity_cfg` | 配置头 | 逻辑任务→核映射（文档化 + 编译检查） |
| `health` | 双核 | 心跳、越界检测、死锁探针 |

### 8.2 任务创建接口（AMP）

AMP 下“亲和”通过**只在目标核镜像中创建该任务**实现：

```c
/* affinity_cfg.h —— 逻辑配置，防止误创建到错误镜像 */
typedef enum { CORE_CPU0 = 0, CORE_CPU1 = 1 } CoreId;

typedef struct {
    const char *name;
    CoreId      core;
    UBaseType_t prio;
    uint16_t    stack_words;
    void      (*entry)(void *);
} TaskDesc;

#if defined(BUILD_FOR_CPU0)
#  define THIS_CORE CORE_CPU0
#elif defined(BUILD_FOR_CPU1)
#  define THIS_CORE CORE_CPU1
#else
#  error "Define BUILD_FOR_CPU0 or BUILD_FOR_CPU1"
#endif

static inline BaseType_t Task_CreateIfLocal(const TaskDesc *d)
{
    if (d->core != THIS_CORE) {
        return pdPASS; /* 非本核：跳过 */
    }
    return xTaskCreate(d->entry, d->name, d->stack_words,
                       NULL, d->prio, NULL);
}
```

统一任务表（两镜像链接同一张表，运行时过滤）：

```c
static const TaskDesc kTasks[] = {
    { "tBootMgr",  CORE_CPU0, 4, 256, BootMgrTask },
    { "tNetSvc",   CORE_CPU0, 3, 1024, NetSvcTask },
    { "tCtrlLoop", CORE_CPU1, 6, 512, CtrlLoopTask },
    { "tAdcProc",  CORE_CPU1, 5, 512, AdcProcTask },
    /* ... */
};
```

### 8.3 IPC API

```c
typedef enum {
    IPC_MSG_HEARTBEAT = 1,
    IPC_MSG_SETPOINT  = 2,
    IPC_MSG_TELEMETRY = 3,
    IPC_MSG_FAULT     = 4
} IpcMsgType;

typedef struct {
    uint16_t type;
    uint16_t len;
    uint32_t seq;
    uint8_t  payload[56]; /* 固定槽，避免动态分配 */
} IpcMsg;

BaseType_t Ipc_Send(CoreId to, const IpcMsg *msg, TickType_t timeout);
BaseType_t Ipc_Recv(IpcMsg *msg, TickType_t timeout); /* 本核接收任务调用 */
```

发送路径：

1. 在对应方向 ring 取空槽（满则按策略丢弃或阻塞等待）。
2. `memcpy` 到共享槽；必要时 D-Cache flush（若 cacheable）。
3. 更新 `write_idx`；`dsb`；发 SGI 门铃。

接收路径：

1. 任务被通知唤醒。
2. 读 `read_idx != write_idx` 的槽；invalidate（若需要）。
3. 拷到本地；推进 `read_idx`；处理消息。

### 8.4 同步与一致性规则

1. **禁止**跨核直接操作对端 FreeRTOS 对象（Queue/Semaphore/TaskHandle）。
2. 共享区除 ring 索引外的业务字段，遵循单写者原则或加**硬件自旋锁**（慎用，避免优先级反转）。
3. 跨核临界数据使用 `volatile` + 内存屏障（`dmb`/`dsb`）。
4. 若使用自旋锁，持锁时间必须极短，且禁止持锁时关调度过久。

---

## 9. SMP 方案设计（备选）

当选择单一 FreeRTOS SMP 内核时：

### 9.1 关键配置

```c
#define configNUMBER_OF_CORES                2
#define configUSE_CORE_AFFINITY              1
#define configRUN_MULTIPLE_PRIORITIES        1
#define configUSE_TASK_PREEMPTION_DISABLE    1  /* 按端口支持情况 */
```

### 9.2 任务绑定 API

```c
#if ( configUSE_CORE_AFFINITY == 1 )
    UBaseType_t mask = (1U << 1); /* 仅 CPU1 */
    vTaskCoreAffinitySet(taskHandle, mask);
#endif
```

或在创建时（若端口提供扩展创建 API）指定 mask。

### 9.3 SMP 额外要求

- 端口需实现：核间调度 IPI、自旋锁、逐核 tick 或协调 tick。
- 所有驱动 ISR 与任务访问共享驱动状态必须 SMP 安全。
- Zynq 上需验证 SCU 开启、外设寄存器访问互斥。
- 建议先在 AMP 落地业务，再评估迁移 SMP。

---

## 10. 与 PL / 驱动的交界

| 接口 | 约定 |
|------|------|
| AXI-MM | CPU1 控制回路读写寄存器；地址须在本核 MMU 映射可访问区（A9 为 MMU，非 MPU） |
| IRQ_F2P | 绑定到 CPU1；ISR 通知 `tAdcProc` |
| DMA | 描述符放 Non-cache 或严格 cache 维护；完成中断与处理任务同核 |
| 看门狗 | 建议由硬实时核（CPU1）周期喂狗；CPU0 异常不得阻塞喂狗路径 |

---

## 11. FreeRTOS 配置要点（每镜像）

```c
#define configCPU_CLOCK_HZ              /* 与实际 PS 时钟一致 */
#define configTICK_RATE_HZ              1000
#define configMAX_PRIORITIES            8
#define configMINIMAL_STACK_SIZE        256
#define configTOTAL_HEAP_SIZE           (256 * 1024)  /* 按核负载调整 */
#define configUSE_MUTEXES               1
#define configUSE_TIMERS                1
#define configCHECK_FOR_STACK_OVERFLOW  2
#define configUSE_MALLOC_FAILED_HOOK    1
#define configASSERT(x)                 /* 失败停机并打印核号 */
```

AMP 下两镜像可使用不同 `configTOTAL_HEAP_SIZE`（CPU1 控制核可更小更确定）。

---

## 12. 可观测性与调试

| 手段 | 用途 |
|------|------|
| UART0 / UART1 分核日志 | 前缀打印 `[CPU0]` / `[CPU1]` |
| 共享区心跳字段 | 互监存活 |
| GPIO 翻转测周期 | 示波器测 `tCtrlLoop` 抖动 |
| FreeRTOS+Trace / SystemView | 单核追踪；AMP 需双实例或自定义事件 |
| XSDB / JTAG 双核 attach | 断点、寄存器、MMU |
| 运行时 `uxTaskGetSystemState` | 栈高水位 |

**断言宏建议携带核 ID：**

```c
#define configASSERT(x) do { \
    if ((x) == 0) { \
        LogPanic("ASSERT CPU%u %s:%d", GetCpuId(), __FILE__, __LINE__); \
        taskDISABLE_INTERRUPTS(); for(;;){} \
    } \
} while(0)
```

---

## 13. 测试计划

### 13.1 单元 / 模块

| 用例 | 期望 |
|------|------|
| Ring 单写单读 10^6 次 | 无丢失（非满载）或 drop_cnt 符合策略 |
| SGI 门铃延迟 | 统计 P50/P99 |
| 错误核创建过滤 | CPU0 镜像不出现 CPU1 专属任务名 |

### 13.2 集成

| 用例 | 期望 |
|------|------|
| 冷启动握手 | CPU1 在超时前就绪 |
| 控制环 1 ms | 抖动在指标内；CPU0 网络洪泛时 CPU1 抖动不明显 |
| 中断风暴 | 绑核后对端核 CPU 占用不升高 |
| Cache 错误注入 | 故意漏 flush 能被测试抓到；正式路径无脏读 |

### 13.3 长时间

- 12–72 h soak：心跳、drop_cnt、栈高水位、堆剩余。

---

## 14. 风险与对策

| 风险 | 影响 | 对策 |
|------|------|------|
| 共享区 Cache 一致性错误 | 偶发数据错乱 | 默认 Non-cache IPC；评审所有共享指针 |
| CPU1 未正确唤醒 | 系统半残 | 启动超时告警；UART 打印入口地址 |
| 中断误绑双核 | 双处理/丢中断 | 启动时 dump GIC target 表 |
| 跨核直接碰 FreeRTOS 对象 | HardFault/死锁 | 代码规范 + Code Review 清单 |
| 链接脚本重叠 | 静默踩内存 | CI 检查 map 文件区间不相交 |
| SMP 端口不成熟 | 难查竞态 | 量产优先 AMP |

---

## 15. 实现里程碑

| 阶段 | 交付物 |
|------|--------|
| M1 | 双镜像空工程可分别在 CPU0/CPU1 跑 blink + UART |
| M2 | SharedIPC + SGI 互通；心跳跑通 |
| M3 | 任务表按核创建；示例控制任务在 CPU1 |
| M4 | 外设 IRQ 绑核；抖动与占用测量报告 |
| M5 | 健康监控、看门狗、掉电/复位策略 |
| M6 | （可选）评估 SMP 原型与亲和 API |

---

## 16. 目录结构建议

```
fw/
  common/
    include/affinity_cfg.h
    include/ipc_shm.h
    src/ipc_shm.c
  cpu0/
    src/main_cpu0.c
    src/tasks_cpu0.c
    lscript_cpu0.ld
    FreeRTOSConfig.h
  cpu1/
    src/main_cpu1.c
    src/tasks_cpu1.c
    lscript_cpu1.ld
    FreeRTOSConfig.h
  docs/
    ZYNQ7000_FREERTOS_DUAL_CORE_DESIGN.md  /* 本文档 */
```

---

## 17. 验收标准

1. 上电后 CPU0/CPU1 均进入 FreeRTOS 调度，串口可见分核日志。
2. 任务列表与第 4.3 节映射一致：CPU1 上可查询到控制类任务，CPU0 上为管理类任务。
3. 核间消息往返成功，连续运行无协议魔数破坏。
4. 指定 PL/外设中断仅在目标核响应（GIC 与 ISR 计数验证）。
5. 在 CPU0 人为制造负载时，CPU1 周期任务抖动仍满足项目指标。

---

## 附录 A：OpenAMP 可选集成

若希望标准化 RPMsg：

- CPU0 作 master，CPU1 作 remote（或相反，按 Xilinx 示例）。
- 使用 `libmetal` + `open-amp`，virtio 描述符放在共享区。
- 仍建议保留“任务只在本核创建”的亲和模型；RPMsg 仅替换第 8.3 节自定义 IPC。

## 附录 B：SMP 亲和速查

```c
TaskHandle_t h;
xTaskCreate(CtrlLoopTask, "tCtrl", 512, NULL, 6, &h);
vTaskCoreAffinitySet(h, (1u << 1)); /* 钉死在 core1 */
```

查询：

```c
UBaseType_t m = vTaskCoreAffinityGet(h);
```

## 附录 C：评审检查清单

- [ ] 双镜像链接区间无重叠
- [ ] IPC 区 MMU 属性已确认
- [ ] 每核 tick 源独立且频率正确
- [ ] 所有 SPI 的 CPU target 已表固化
- [ ] 无跨核 FreeRTOS API 对象共享
- [ ] CPU1 启动地址与入口一致
- [ ] 栈溢出钩子与 malloc 失败钩子已启用
- [ ] 双核心跳与超时复位策略已定义
- [ ] 第 5.1 节内存表已替换为板级最终地址（不再保留示例 TBD）
- [ ] 附录 D 中“未核对/待板级确认”项已关闭或有豁免记录

---

## 附录 D：准确性说明与参考文献

### D.1 文档定位与可信度

本文初版为基于 Zynq / FreeRTOS 领域知识整理的**设计基线**，并非在撰稿时对每一句做官方手册逐条签核。  
v1.2 起增加本附录：对关键硬件与启动事实对照 AMD/Xilinx 与 FreeRTOS 公开资料做了**抽查核对**；对任务划分、示例地址、延迟指标等仍明确标为**工程模板 / TBD**，落地前须板级确认。

| 可信度标签 | 含义 |
|------------|------|
| **已核对** | 与下列权威资料表述一致，可作为设计前提 |
| **工程建议** | 业界常见做法或本文推荐，合理但非唯一标准答案 |
| **TBD / 板级** | 示例值或目标值；必须按具体板卡、BSP、实测改写 |
| **待端口确认** | 依赖具体 FreeRTOS/BSP 移植是否支持，不能默认开箱即用 |

### D.2 已核对项

| 主题 | 结论摘要 | 主要依据 |
|------|----------|----------|
| 双核 Cortex-A9；每核私有 L1；共享 L2（PL310，典型 512 KB） | 正确 | UG585（L2 / SCU 章节） |
| SCU 参与 L1 数据一致性；I/D 之间一致性需软件维护 | 正确 | UG585 |
| CPU1 由 BootROM 置 WFE；CPU0 写 `0xFFFFFFF0` 后 `SEV` 唤醒 | 正确 | UG585 *Starting Code on CPU 1* |
| `0xFFFFFE00`～`0xFFFFFFF0` 启动相关保留 | 正确 | UG585 |
| GIC 可按 CPU target 将中断路由到 CPU0 / CPU1 / 双核 | 正确 | UG585（ICDIPTR / targeting） |
| CPU1 入口须 **32-bit 对齐** 的 ARM-32 代码 | 正确（勿写成 32 字节对齐） | UG585 Starting Code on CPU 1 |
| OCM 总量 256 KB，可按 64 KB 段映射高低端；`0xFFFF0000` 为最高一段 64 KB | 正确 | UG585 OCM 章节 |
| `0xFFFFFE00`～`0xFFFFFFF0` 与高端 OCM 地址重叠，IPC 须避让 | 正确 | UG585 Starting Code on CPU 1 |
| FreeRTOS Zynq demo 常用 CPU 私有定时器（PPI ID 29）作 tick | 正确 | FreeRTOS CORTEX_A9_Zynq demo |
| Zynq-7000 GIC 为 MPCore 集成 GIC（GICv1 模型），不是 GIC-400 | 正确 | UG585 |
| AMP 双镜像 + 共享内存 / 信号量式握手为官方推荐路径之一 | 正确（示例多为 bare-metal） | XAPP1079、XAPP1078 |
| FreeRTOS SMP 存在 `configNUMBER_OF_CORES`、`configUSE_CORE_AFFINITY`、`vTaskCoreAffinitySet` | API 真实 | FreeRTOS SMP 文档 / Kernel |

### D.3 工程建议项（非唯一标准）

| 主题 | 说明 |
|------|------|
| 量产优先 AMP，SMP 作备选 | 基于 Zynq 生态成熟度与故障隔离的工程判断；非芯片强制 |
| IPC 默认 Non-cacheable + SGI 门铃 | 常见稳妥做法；也可用 OCM、OpenAMP/RPMsg 或 cacheable+软件维护 |
| 管理任务放 CPU0、硬实时放 CPU1 | 推荐分区策略；可按产品改 |
| 禁止跨核直接操作对方 FreeRTOS 对象（AMP） | 正确的隔离原则；AMP 下两内核本不共享这些对象 |

### D.4 TBD / 板级确认项

| 主题 | 文档中的表述 | 落地要求 |
|------|--------------|----------|
| DDR 分区基址与大小 | 如 `0x00100000` / `0x04100000`、64 MB | 按板卡改；CI 查 map 不相交 |
| IPC 区绝对地址与长度 | OCM 或 DDR 示例 | 写进链接脚本与 MMU 表 |
| CPU1 镜像入口 | 示例 `0x04100000` | 与 ELF/FSBL 一致；写入 `0xFFFFFFF0` 的是该入口 |
| 任务表、优先级、周期 | 第 4.3 节示例 | 按业务重做 |
| 核间延迟“典型 &lt; 数十 µs” | 设计目标 | 示波器 / 计数器实测 P50/P99 |
| SGI 号（文中示例 #15） | 示例 | 避开已占用 SGI；两镜像约定一致 |
| `configTICK_RATE_HZ`、堆大小等 | 建议值 | 按负载与测量调整 |
| 器件主频（667/766/866 MHz 等） | 视器件 | 查具体型号与约束 |

### D.5 待端口 / 生态确认项

| 主题 | 风险 | 建议 |
|------|------|------|
| Zynq-7000 上 FreeRTOS **SMP** 官方完整端口 | 成熟度因 BSP/版本而异 | 量产勿默认 SMP；先 AMP |
| 双 FreeRTOS AMP（而非 Linux+BM / BM+BM） | XAPP 示例多为其它组合 | 可借鉴启动与内存隔离，IPC 自研或 OpenAMP |
| OpenAMP 主从角色与内存布局 | 依赖所选示例工程 | 按 AMD/Xilinx OpenAMP 例程裁剪 |
| CPU1 曾被拉起后再休眠/复位 | 仅写 `0xFFFFFFF0`+SEV 可能不够 | 参考 AR#53828 / XAPP 复位再入 WFE 流程 |

### D.6 参考文献

| 编号 | 文献 | 用途 |
|------|------|------|
| [1] | AMD/Xilinx **UG585** *Zynq-7000 SoC Technical Reference Manual* | PS 架构、Cache/SCU/L2、GIC、CPU1 启动 |
| [2] | UG585 章节 *Starting Code on CPU 1* | `0xFFFFFFF0`、SEV、保留地址 |
| [3] | **XAPP1079** *Simple AMP: Bare-Metal System Running on Both Cortex-A9 Processors* | AMP 双核、内存/OCM、拉核示例 |
| [4] | **XAPP1078** *Simple AMP: Linux and Bare-Metal on Both Zynq Processors* | AMP 异构、FSBL/启动向量实践 |
| [5] | Xilinx **AR#53828**（CPU1 复位 / 再拉起相关） | CPU1 非 WFE 时的恢复步骤 |
| [6] | FreeRTOS SMP 说明（[SMP.md](https://github.com/FreeRTOS/FreeRTOS-SMP-Demos/blob/main/SMP.md)） | 亲和 API 与 SMP 配置项 |
| [7] | FreeRTOS-Kernel 模板 `FreeRTOSConfig.h`（SMP 段） | `configNUMBER_OF_CORES` 等宏 |
| [8] | OpenAMP / libmetal 官方文档与 AMD 例程 | 可选标准化 RPMsg IPC |
| [9] | Arm Cortex-A9 MPCore / GIC 架构文档 | SGI、亲和、一致性背景 |
| [10] | 项目板级资料：原理图、FSBL、`lscript.ld`、Vivado 地址、BSP | **最终地址与外设绑定的权威来源** |

在线入口（可能随 AMD 文档站点改版）：

- UG585：https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM  
- Starting Code on CPU 1：https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM/Starting-Code-on-CPU-1  

### D.7 使用本文时的建议读法

1. 把 **D.2** 当作可依赖的硬件/协议前提。  
2. 把 **D.3** 当作评审时可挑战的设计选择。  
3. 把 **D.4 / D.5** 当成开工前的检查单，关闭前不要冻结内存图与量产架构。  
4. 发生争议时，以 **[1][2][10]** 为准，而不是以本文示例地址为准。

---

## 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| 1.0 | 2026-12-07 | 初版：AMP 主方案 + SMP 备选，覆盖亲和、内存、启动、IPC、中断与验收 |
| 1.1 | 2026-12-07 | 增加 Word 版与架构/启动/内存/IPC/中断等示意图 |
| 1.2 | 2026-12-07 | 附录 D：准确性说明、已核对/TBD 分项、参考文献；内存表示例标为板级 TBD |
| 1.3 | 2026-12-07 | 修正图 5/§6：补 CPU1 WFE、强调先写 0xFFFFFFF0 再 SEV；心跳改由调度后 tBootMgr 完成；澄清 SEV≠SGI |
| 1.4 | 2026-12-07 | 审查修正：入口为 32-bit 对齐非 32 字节；GIC 非 GIC-400；OCM 高段通常 64KB；TTC 为 SPI；magic 非法十六进制；4.1 任务域标注；tBootMgr 职责；A9 用 MMU |
| 1.5 | 2026-12-07 | 再审：IPC 默认改推 DDR 并避让 OCM/Boot 保留重叠；RingCtrl 与全局头分离；私有定时器 vs Global Timer；同步 Word/图中 tBootMgr 文案 |
