# Explaining the project in an interview

“I built a pytest framework that validates a dedicated QEMU NVMe namespace through Linux
nvme-cli. The important design choices are fail-closed device approval, deterministic data
integrity checks, explicit capability skips, and evidence that distinguishes infrastructure
errors from assertion failures. The unit suite exercises parsers and safety policy without
touching a disk. A separate Linux guest path performs actual emulated command execution.”

Walk through one write case: approve identity and unused namespace, derive active LBA size,
check transfer boundaries, generate SHAKE-256 bytes, issue write and Flush, read back, compare
bytes, retain every command. Explain zero-based NVMe block counts and why Flush in emulation
cannot establish real SSD power-loss behavior.

For OCP, explain the narrow C0h version 5 parser and QEMU backend counters. For reset, explain
bounded readiness polling and identity revalidation. For recovery, explain that emulator
termination can drain I/O and does not model capacitor-backed PLP. For PCIe, distinguish
virtual enumeration from physical link testing.

Truthful resume bullets (read the verification record before describing execution):

- Implemented a Python/pytest NVMe validation framework with deterministic I/O checks,
  controller reset polling, configurable health thresholds and guarded QEMU device access.
- Added binary-safe command evidence, HTML/JSON reports and requirement-to-test traceability
  that distinguishes passed, failed, skipped and fixture-error outcomes.
- Developed unit and mocked-infrastructure coverage for command failures, timeout handling,
  device safety checks, log parsing and reporting, with separate CI paths for local and
  emulator-backed validation.

Do not add hardware testing, measured performance, PLP validation, full OCP compliance, or
successful emulator runs to a resume unless the corresponding execution evidence exists.
