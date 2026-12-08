#ifndef APP_TASKS_H
#define APP_TASKS_H

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Create all lab tasks on CPU0 before vTaskStartScheduler().
 * S1: two probe tasks pinned to core0 / core1 printing portGET_CORE_ID().
 */
void App_CreateTasks(void);

#ifdef __cplusplus
}
#endif

#endif /* APP_TASKS_H */
