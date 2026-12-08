/*
 * SMP lab FreeRTOSConfig skeleton for Zynq-7000.
 *
 * Vivado/SDK 2017.4 note:
 *   Stock freertos901_xilinx (FreeRTOS 9.0.1) has NO SMP. Do not paste these
 *   SMP options into the 9.0.1 BSP and expect it to work. Import a modern
 *   SMP-capable FreeRTOS Kernel first, then merge board-specific GIC/clock
 *   settings from the SDK 2017.4 template.
 */
#ifndef FREERTOS_CONFIG_H
#define FREERTOS_CONFIG_H

#include <stdint.h>

/******************************************************************************/
/* Board-specific — MUST be filled from your BSP / xparameters.h                  */
/******************************************************************************/
#ifndef configCPU_CLOCK_HZ
#define configCPU_CLOCK_HZ                666666687UL /* TBD: match PS CPU clk */
#endif

#define configTICK_RATE_HZ                1000
#define configMAX_PRIORITIES              8
#define configMINIMAL_STACK_SIZE          256
#define configTOTAL_HEAP_SIZE             (256 * 1024)
#define configUSE_MUTEXES                 1
#define configUSE_RECURSIVE_MUTEXES       1
#define configUSE_COUNTING_SEMAPHORES     1
#define configUSE_TIMERS                  1
#define configTIMER_TASK_PRIORITY         (configMAX_PRIORITIES - 1)
#define configTIMER_QUEUE_LENGTH          8
#define configTIMER_TASK_STACK_DEPTH      512
#define configUSE_IDLE_HOOK               0
#define configUSE_TICK_HOOK               0
#define configUSE_MALLOC_FAILED_HOOK      1
#define configCHECK_FOR_STACK_OVERFLOW    2
#define configUSE_TRACE_FACILITY          1
#define configGENERATE_RUN_TIME_STATS     0 /* enable later for LB metrics */

#define configUSE_16_BIT_TICKS            0
#define configIDLE_SHOULD_YIELD           1
#define configUSE_PREEMPTION              1
#define configUSE_TIME_SLICING            1

/******************************************************************************/
/* SMP — unified task model / load-balance lab                                */
/******************************************************************************/
#define configNUMBER_OF_CORES             2
#define configUSE_CORE_AFFINITY           1
#define configRUN_MULTIPLE_PRIORITIES     1
#define configUSE_TASK_PREEMPTION_DISABLE 1
#define configIDLE_AFFINITY               1
#define configTIMER_SERVICE_TASK_CORE_AFFINITY  (1u << 0)

/******************************************************************************/
/* Cortex-A / GIC — copy addresses from vendor CA9 port template              */
/******************************************************************************/
/* #define configINTERRUPT_CONTROLLER_BASE_ADDRESS ... */
/* #define configINTERRUPT_CONTROLLER_CPU_INTERFACE_OFFSET ... */
/* #define configUNIQUE_INTERRUPT_PRIORITIES ... */
/* #define configMAX_API_CALL_INTERRUPT_PRIORITY ... */

#define configASSERT(x)                                   \
    do {                                                  \
        if ((x) == 0) {                                   \
            taskDISABLE_INTERRUPTS();                     \
            for (;;) {                                    \
            }                                             \
        }                                                 \
    } while (0)

/* Map to FreeRTOS port-provided handlers once linked with SMP CA9 port. */
#define configSETUP_TICK_INTERRUPT()      /* board installs per-core tick */
#define configCLEAR_TICK_INTERRUPT()      /* board clears private timer */

#endif /* FREERTOS_CONFIG_H */
