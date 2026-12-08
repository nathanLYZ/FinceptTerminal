#ifndef BOARD_SMP_H
#define BOARD_SMP_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/** Init UART (or semihost) early logs on CPU0. */
void Board_EarlyInit(void);

/** Enable SCU, program shareable DDR MMU attrs for app regions. */
void Board_InitMmuScuShareable(void);

/** Init GIC distributor once (CPU0). */
void Board_InitGicDistributor(void);

/** Init this core's GIC CPU interface. */
void Board_InitGicCpuInterface(uint32_t core_id);

/** Program private timer tick for this core (PPI ID 29 recommended). */
void Board_SetupPrivateTick(uint32_t core_id);

/**
 * Release CPU1: write entry to 0xFFFFFFF0, DSB, SEV.
 * entry must be 32-bit-aligned ARM-32 code in THIS image.
 */
void Board_StartSecondaryCore(uint32_t entry_addr);

/** Optional: AR#53828 path if CPU1 is not in BootROM WFE. */
void Board_ResetSecondaryToWfe(void);

/** Blocking / polled UART print (SMP-safe enough for S1 if pinned or locked). */
void Board_Print(const char *msg);

#ifdef __cplusplus
}
#endif

#endif /* BOARD_SMP_H */
