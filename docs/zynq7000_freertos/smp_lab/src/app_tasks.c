#include "app_tasks.h"

#include "FreeRTOS.h"
#include "task.h"

#include "board_smp.h"

#include <stddef.h>
#include <stdio.h>

/*
 * 0 = LB-0: probes pinned (S1 default)
 * 1 = LB-1: optional worker may run on either core (use after S1 pass)
 */
#ifndef SMP_LAB_LB_MODE
#define SMP_LAB_LB_MODE 0
#endif

static void prvFormatCoreLine(char *buf, size_t len, const char *tag)
{
    /* portGET_CORE_ID provided by SMP port. */
    (void)snprintf(buf, len, "[%s] core=%u\r\n", tag, (unsigned)portGET_CORE_ID());
}

static void prvProbeTask(void *arg)
{
    const char *tag = (const char *)arg;
    char line[48];

    for (;;) {
        prvFormatCoreLine(line, sizeof(line), tag);
        Board_Print(line);
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

#if (SMP_LAB_LB_MODE == 1)
static void prvWorkerTask(void *arg)
{
    (void)arg;
    volatile uint32_t sink = 0;

    for (;;) {
        for (uint32_t i = 0; i < 10000U; i++) {
            sink += i;
        }
        vTaskDelay(1);
    }
}
#endif

void App_CreateTasks(void)
{
    TaskHandle_t h0 = NULL;
    TaskHandle_t h1 = NULL;

    (void)xTaskCreate(prvProbeTask, "probe0", 256, (void *)"probe0", 3, &h0);
    (void)xTaskCreate(prvProbeTask, "probe1", 256, (void *)"probe1", 3, &h1);

#if (configUSE_CORE_AFFINITY == 1)
    if (h0 != NULL) {
        vTaskCoreAffinitySet(h0, (1u << 0));
    }
    if (h1 != NULL) {
        vTaskCoreAffinitySet(h1, (1u << 1));
    }
#endif

#if (SMP_LAB_LB_MODE == 1)
    {
        TaskHandle_t hw = NULL;
        (void)xTaskCreate(prvWorkerTask, "worker", 256, NULL, 2, &hw);
#if (configUSE_CORE_AFFINITY == 1)
        if (hw != NULL) {
            vTaskCoreAffinitySet(hw, (1u << 0) | (1u << 1));
        }
#endif
    }
#endif
}
