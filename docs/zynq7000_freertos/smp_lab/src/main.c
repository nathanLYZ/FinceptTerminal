/*
 * CPU0 entry for Zynq-7000 FreeRTOS SMP lab (S1).
 * Integrate with SMP-capable CA9 port + board BSP.
 */
#include "FreeRTOS.h"
#include "task.h"

#include "app_tasks.h"
#include "board_smp.h"

extern void prvSecondaryCoreEntry(void);

int main(void)
{
    Board_EarlyInit();
    Board_Print("[S1] boot CPU0\r\n");

    Board_InitMmuScuShareable();
    Board_InitGicDistributor();
    Board_InitGicCpuInterface(0);
    Board_SetupPrivateTick(0);

    /* Unified task model: create everything on CPU0, place via affinity. */
    App_CreateTasks();

    Board_Print("[S1] release CPU1\r\n");
    Board_StartSecondaryCore((uint32_t)prvSecondaryCoreEntry);

    vTaskStartScheduler();

    /* Should never reach here. */
    Board_Print("[S1] ERROR: scheduler returned\r\n");
    for (;;) {
    }
    return 0;
}

void vApplicationMallocFailedHook(void)
{
    Board_Print("[S1] malloc failed\r\n");
    taskDISABLE_INTERRUPTS();
    for (;;) {
    }
}

void vApplicationStackOverflowHook(TaskHandle_t xTask, char *pcTaskName)
{
    (void)xTask;
    (void)pcTaskName;
    Board_Print("[S1] stack overflow\r\n");
    taskDISABLE_INTERRUPTS();
    for (;;) {
    }
}
