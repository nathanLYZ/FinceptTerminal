# S1 Port / 板级检查清单

全部勾选前，不要进入 LB-1 负载均衡试验。

## 工具链门禁（Vivado / SDK 2017.4）

- [ ] 已确认使用的是 **SDK 2017.4**（不是 Vitis）
- [ ] 已确认 **没有**使用自带 `freertos901_xilinx` 直接当 SMP（9.0.1 无 SMP）
- [ ] 若仍用 2017.4：已手动接入含 SMP 的 Kernel + CA9 SMP port（见 `SDK_2017_4.md`）
- [ ] 或者：本阶段改走 **AMP**，SMP S1 推迟

## Kernel / Config

- [ ] FreeRTOS Kernel 支持 SMP（`configNUMBER_OF_CORES == 2`）——**版本须远新于 9.0.1**
- [ ] `configUSE_CORE_AFFINITY == 1`
- [ ] `FreeRTOSConfig.h` 中时钟、`configTICK_RATE_HZ` 与板级一致

## Port（缺一不可）

- [ ] `portGET_CORE_ID()` 返回 0/1
- [ ] 双核临界区使用自旋锁（不仅是关本核中断）
- [ ] Yield IPI/SGI：一核 `taskYIELD` 可踢另一核
- [ ] 每核私有定时器 tick（推荐 PPI ID 29）或已验证的协调 tick
- [ ] Secondary core 启动路径（CPU1 进入调度循环）
- [ ] 每核 IRQ/SVC/SYS 栈

## 硬件 / MMU

- [ ] SCU 已开
- [ ] 应用 DDR 映射为 Normal Shareable
- [ ] 外设区 Device / Strongly-ordered
- [ ] 单一 ELF；CPU1 入口为镜像内 `secondary` 符号且 **32-bit 对齐 ARM-32**

## 启动协议

- [ ] 先写 `0xFFFFFFF0` 再 `DSB` + `SEV`
- [ ] 若 CPU1 曾被拉起：按 AR#53828 复位回 WFE 后再拉
- [ ] 避开破坏 `0xFFFFFE00`–`0xFFFFFFF0` Boot 保留区（除非已完成二次拉起协议）

## S1 验收

- [ ] UART 可见 CPU0 / CPU1 探针日志
- [ ] `portGET_CORE_ID()` 在两探针任务上分别为 0 和 1（LB-0 钉核时）
- [ ] 至少 soak 一段时间无 HardFault / 复位（建议先 1h，再 12h）
