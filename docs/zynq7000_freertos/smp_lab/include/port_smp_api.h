#ifndef PORT_SMP_API_H
#define PORT_SMP_API_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Start the FreeRTOS scheduler loop on the given core.
 * Provided by a Zynq SMP port — not present in unicore CA9 ports.
 * core_id: 0 = primary (usually called via vTaskStartScheduler),
 *          1 = secondary entry path.
 */
void xPortStartSchedulerOnCore(int32_t core_id);

#ifdef __cplusplus
}
#endif

#endif /* PORT_SMP_API_H */
