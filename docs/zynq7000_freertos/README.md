# Zynq-7000 FreeRTOS 双核设计文档（Word）

- **Word 正文：** `Zynq7000_FreeRTOS_Dual_Core_Design.docx`
- **示意图：** `figures/fig01_*.png` … `fig08_*.png`
- **Markdown 版：** `../ZYNQ7000_FREERTOS_DUAL_CORE_DESIGN.md`
- **SMP 试验仓（下一步 S1）：** [`smp_lab/`](./smp_lab/) — 单镜像双核 idle / 打印 `core id` 骨架

## 重新生成 Word

```bash
pip install python-docx pillow matplotlib
python3 docs/zynq7000_freertos/generate_docx.py
```

需要系统已安装中文字体（如文泉驿微米黑 `/usr/share/fonts/truetype/wqy/wqy-microhei.ttc`）。

## SMP 试验下一步

见 `smp_lab/README.md`、`smp_lab/SDK_2017_4.md`、`smp_lab/CHECKLIST_S1.md`。

若工具链是 **Vivado/SDK 2017.4**：自带 FreeRTOS 9.x **无 SMP**；建议先 AMP 双核。

- **路线 A（SD 启动）：** [`AMP_SD_BOOT_SDK_2017_4.md`](./AMP_SD_BOOT_SDK_2017_4.md)
- **路线 A（QSPI Flash 启动）：** [`AMP_QSPI_BOOT_SDK_2017_4.md`](./AMP_QSPI_BOOT_SDK_2017_4.md)
- 路线 A 总步骤 / JTAG 备选：[`AMP_SDK_2017_4_STEPS.md`](./AMP_SDK_2017_4_STEPS.md)
- SMP 约束说明：`smp_lab/SDK_2017_4.md`
