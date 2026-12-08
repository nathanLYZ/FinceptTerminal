/*
 * CPU1 entry — same ELF as CPU0. Must be ARM-32, 32-bit aligned.
 * The SMP port must provide a way for this core to enter the scheduler
 * (name varies; replace the stub call with your port API).
 */
#include "FreeRTOS.h"
#include "task.h"

#include "board_smp.h"
#include "port_smp_api.h"

void prvSecondaryCoreEntry(void)
{
    Board_InitGicCpuInterface(1);
    Board_SetupPrivateTick(1);
    Board_Print("[S1] CPU1 online\r\n");

    /*
     * Enter scheduling on core 1. Official unicore ports do not have this;
     * your Zynq SMP port must implement it (or equivalent).
     */
    xPortStartSchedulerOnCore(1);

    Board_Print("[S1] ERROR: CPU1 scheduler returned\r\n");
    for (;;) {
    }
}
