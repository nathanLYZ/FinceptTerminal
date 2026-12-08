/*
 * Board stubs — replace bodies with Zynq BSP calls (xil_mmu, xscugic, xscutimer,
 * xil_io, xil_exception, uartps). Kept here so the lab tree reviews cleanly.
 */
#include "board_smp.h"
#include "port_smp_api.h"

#include <stddef.h>

#define CPU1_START_ADDR 0xFFFFFFF0U

static volatile uint32_t s_board_stub_flags;

void Board_EarlyInit(void)
{
    /* TODO: init UART0 baud, clocks as needed for early prints. */
    s_board_stub_flags |= 1U;
}

void Board_InitMmuScuShareable(void)
{
    /*
     * TODO:
     * - Enable SCU
     * - Map application DDR as Normal Shareable (write-back)
     * - Keep peripherals Device / Strongly-ordered
     */
    s_board_stub_flags |= 2U;
}

void Board_InitGicDistributor(void)
{
    /* TODO: XScuGic distributor init once on CPU0. */
    s_board_stub_flags |= 4U;
}

void Board_InitGicCpuInterface(uint32_t core_id)
{
    (void)core_id;
    /* TODO: enable this core's GIC CPU interface + priorities. */
    s_board_stub_flags |= 8U;
}

void Board_SetupPrivateTick(uint32_t core_id)
{
    (void)core_id;
    /*
     * TODO: configure CPU private timer (IRQ ID 29) at configTICK_RATE_HZ
     * and install FreeRTOS_Tick_Handler for THIS core.
     */
    s_board_stub_flags |= 16U;
}

void Board_StartSecondaryCore(uint32_t entry_addr)
{
    /*
     * UG585 order (required):
     *   1) write entry to 0xFFFFFFF0
     *   2) dsb
     *   3) sev
     *
     * Example with Xilinx IO (uncomment when BSP linked):
     *
     *   Xil_Out32(CPU1_START_ADDR, entry_addr);
     *   dsb();
     *   sev();
     *
     * If CPU1 is not in BootROM WFE, call Board_ResetSecondaryToWfe() first
     * (AR#53828).
     */
    (void)CPU1_START_ADDR;
    (void)entry_addr;
    s_board_stub_flags |= 32U;
}

void Board_ResetSecondaryToWfe(void)
{
    /*
     * TODO: implement AR#53828 sequence when secondary soft-reset is needed:
     * restore WFE stub at 0xFFFFFF00, branch at 0x0, SLCR A9_CPU_RST_CTRL, then
     * standard 0xFFFFFFF0 + SEV bring-up.
     */
    s_board_stub_flags |= 64U;
}

void Board_Print(const char *msg)
{
    /*
     * TODO: UART send. For S1, either:
     * - pin a print helper to one core, or
     * - protect with a spinlock / critical section.
     */
    (void)msg;
    (void)s_board_stub_flags;
}

/* Weak stub so the tree links without a real SMP port. */
__attribute__((weak)) void xPortStartSchedulerOnCore(int32_t core_id)
{
    (void)core_id;
    for (;;) {
    }
}
