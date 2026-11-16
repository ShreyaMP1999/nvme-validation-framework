# Specification profile and sources

This project validates a narrow emulated profile rather than asserting compliance.

- NVMe baseline: QEMU documents an NVM Express 1.4 controller profile.
  [QEMU NVMe documentation](https://www.qemu.org/docs/master/system/devices/nvme.html).
- Authoring host: QEMU 10.0.2. `-device nvme,help` was executed and exposes `ocp`.
  [Version 10.0.2 controller source](https://github.com/qemu/qemu/blob/v10.0.2/hw/nvme/ctrl.c)
  implements `nvme_ocp_extended_smart_info`: C0h extended SMART, version `0x0005`,
  fixed GUID, backend bytes in the first two 128-bit fields.
- OCP exact tested format version: **SMART / Health Information Extended Log version 5**,
  as implemented by that QEMU release. This is a log-layout version, not an assertion
  that all requirements of an entire OCP Datacenter SSD specification revision are met.
  No broader OCP revision compliance is claimed. The binary parser checks the 512-byte
  layout footer and two counters, not the meaning of every reserved field.
- nvme-cli read/write/compare use zero-based `--block-count`; transfer sizes are bytes.
  [Official read documentation](https://github.com/linux-nvme/nvme-cli/blob/v2.11/Documentation/nvme-read.txt).
  Guest `nvme version` and raw command failures remain part of reproducibility evidence.

QEMU's SMART counters can reset at power cycle; tests do not require counter persistence
across emulator restart. A zero-filled QEMU error log is only structural evidence,
not proof of real SSD error detection or retention.
