---
name: qnx-sdp-8
description: "Knowledge base from \"QNX Software Development Platform 8.0\" by BlackBerry QNX. Use when applying QNX microkernel architecture, IPC, resource managers, BSP/boot optimization, Screen graphics, security policies, or QNX 8.0 migration guidance."
---

<!-- argument-hint: [topic, framework name, or chapter number] -->

# QNX Software Development Platform 8.0
**Author**: BlackBerry QNX | **Pages**: ~8,422 (5,342 HTML sections) | **Chapters**: 8 | **Generated**: 2026-12-06

## How to Use This Skill

- **Without arguments** — load core frameworks below for architecture, IPC, build, security, and debugging decisions
- **With a topic** — ask about `resource manager`, `io-sock`, `secpol`, `screen`, `mkifs`, `devctl`, `tracelogger`, or any topic in the Topic Index; I read the matching chapter before answering
- **With chapter** — ask for `ch01`..`ch08`; I load that specific chapter on demand
- **Browse** — inspect the Chapter Index below to see all 8 guides

When you ask about a topic or API detail not covered in Core Frameworks below, read the relevant chapter file (or search the extracted full text) before answering.

---

## Core Frameworks & Mental Models

### 1. Microkernel + Process Manager (`procnto`) + User-Space Isolation
- **Unscheduled Microkernel, User-Space Subsystems**: `procnto` pairs the preemptible microkernel (threads, IPC, signals, clocks/timers, IST dispatch, sync primitives) with the Process Manager (process lifecycle, virtual memory, pathname prefix tree). Run drivers, filesystems (`devb-*`, `fs-qnx6.so`), graphics (`screen`), and networking (`io-sock`) as MMU-isolated user processes—never monolithic kernel modules (Ch 2, Ch 3).
- **256-Level Priority & Scheduling Model**: Priority `0` is idle; `1..priority-1` (default `63`, tunable via `procnto -P`) are unprivileged; `priority..253` require `PROCMGR_AID_PRIORITY`; `254` is the clock IST (`procnto -C`); `255` is reserved for IPIs. Choose `SCHED_FIFO`, `SCHED_RR` (`4 ×` clock period timeslice), or `SCHED_SPORADIC` (`C`, `N`, `L`, `T`) per thread (Ch 2, Ch 5, Ch 8).
- **Two-Layer Memory Containment**: CPU MMU isolates process address spaces (`procnto`), while `smmuman` programs hardware IOMMU/SMMUs (`smmu-vtd.so`, `smmu-armsmmu.so`, `smmu-armsmmuv3.so`, or `vdev-smmu`) before DMA-capable drivers start (Ch 3).

### 2. Synchronous IPC, Strict Send Hierarchy & IST Interrupts
- **Send-Receive-Reply & POSIX FDs**: Clients connect (`ConnectAttach()` with `_NTO_SIDE_CHANNEL`, or `open()` since POSIX FDs are connection IDs) and block in `MsgSend*()` while servers block in `MsgReceive*()` and unblock clients with `MsgReply*()` or `MsgError()`. Always keep at least one `RECEIVE`-blocked thread per server channel so priority inheritance prevents priority inversion (Ch 2, Ch 5, Ch 7).
- **Strict DAG Send Hierarchy**: Arrange threads and servers in a hierarchy where `MsgSend*()` calls go strictly upward. Never let two peer servers `MsgSend()` to each other. Break cycles by replying immediately and notifying asynchronously via nonblocking pulses (`MsgSendPulse()`, 8-bit code + 64-bit data) or `MsgDeliverEvent()` using client cookies registered via `MsgRegisterEvent()` (Ch 2, Ch 5).
- **Tickless ISTs Over Discontinued ISRs**: QNX OS 8.0 removes `InterruptAttach()`, `InterruptAttachArray()`, and `ClockPeriod()`. Handle hardware interrupts in user-space Interrupt Service Threads via `InterruptAttachThread()` + `InterruptWait(_NTO_INTR_WAIT_FLAGS_UNMASK, NULL)` or `InterruptAttachEvent()` + `InterruptUnmask()`. Arm blocking timeouts atomically via `TimerTimeout()`—never `alarm()` before a blocking call (Ch 2, Ch 5, Ch 8).

### 3. Four-Layer Resource Managers (`iofunc` -> `resmgr` -> `dispatch` -> `thread_pool`)
- **Compose POSIX Semantics Instead of Rewriting Them**: `#include <sys/iofunc.h>` before `<sys/resmgr.h>` and `<sys/dispatch.h>`, and embed `iofunc_attr_t`/`iofunc_ocb_t` as the **first member** of any wrapper struct so `iofunc_*_default()` handlers manage permissions, seek `offset`, reference counts, and combine messages cleanly (Ch 5).
- **Guard Bounds and Lifetimes Explicitly**: Validate `ctp->size` (not `ctp->info.msglen`), check `msg->i.nbytes` against `ctp->info.srcmsglen - ctp->offset - sizeof(msg->i)`, fetch payloads with `resmgr_msgget()`, ignore `msg->i.combine_len` for security, reject unknown types (`> _IO_MAX`) with `MsgError(rcvid, ENOSYS)`, store 64-bit `rcvid_t` (never `int`), and pair `_NTO_CHF_UNBLOCK` / `io_close_dup()` cleanup for blocking handlers (Ch 5, Ch 6, Ch 8).

### 4. Embedded Bring-Up, `io-sock` Networking & High Availability
- **Minimal Primary IFS & Parallel Boot**: Treat primary IFS size (`mkifs`) as cold flash-copy latency. Move secondary apps to secondary IFS, `mkefs` (always odd `spare_blocks`), or `fs-qnx6.so` (COW Power-Safe); redirect `stdout`/`stderr` early (`reopen /dev/ser1`) to avoid polled UART stalls; interleave `waitfor` checks after parallel driver launches; launch `slm` or declarative `plms` DAGs (Ch 3).
- **Modular `io-sock` & HA Supervision**: Load explicit `-m` bus/PHY modules and `devs-*` drivers in `io-sock`, isolate multi-stack NICs with `prefix=` + `sysctl qnx.pnp.<bus>=0` + `qnxdev=`, synchronize interfaces with `if_up -p <iface>` or `dhcpcd` (never `waitfor /dev/socket`), and use HAM + shared-memory Guardian (`/proc/ham`) or `plms` for fault recovery (Ch 2, Ch 3, Ch 8).

### 5. Least-Privilege Security & Execution Trust
- **Security Policies + POSIX Controls Together**: Never rely on UID 0 or type `default` in production. Label every persistent service (`on -T <type> -u <uid>:<gid>`), attach drivers with `secpol_resmgr_attach()`, transition from init to run privileges via `secpol_transition_type(NULL, NULL, 0)`, bootstrap policies with `secpolgenerate` + `secpolcompile` + `secpolpush`, and audit out `iofunc/read` and `iofunc/exec` (Ch 6).
- **Layered Trust & Binary Hardening**: Lock execution with `procnto -qt` (Pathtrust) + QTD (`mount -t qtd -o trusted`), harden `/proc` (`procnto -d 0777 -u 0777`), compile with `-D_FORTIFY_SOURCE=2` (`-O2`/`-Os`), `-fstack-protector-strong`, Full RELRO, and PIE/ASLR, and verify with `qchecksec` (Ch 6).

### 6. Graphics, Diagnostics & API Return Contracts
- **Screen Rendering & `wfd-server`**: Set `SCREEN_PROPERTY_USAGE` before creating buffers, re-query `SCREEN_PROPERTY_RENDER_BUFFERS` inside every render loop before `screen_post_window()`, flush delayed setters with `screen_flush_context(ctx, SCREEN_WAIT_IDLE)` during debug, and deploy `wfd-server` ahead of `screen` when critical clients need isolated display pipelines (Ch 4).
- **Respect Per-API Return Contracts**: Standard QNX calls return `-1` + `errno`; `_r` kernel twins return `-errno`; `devctl()` returns `EOK` or positive `errno` (with `< 16 KB` structs in `__DIO*`/`_IO*`); `MsgReply()` guarantees only `-1` on error; `libqcrypto` routes algorithms via `/etc/qcrypto.conf` tags (Ch 7).

---

## Chapter Index

| # | Title | Key Frameworks & Focus |
|---|---|---|
| [ch01](chapters/ch01-quickstart-guide.md) | Quickstart Guide | Host-Target Split, License-and-Installer Gate, `qnxsdp-env`, `mkqnximage`, `qcc`, VS Code Toolkit |
| [ch02](chapters/ch02-system-architecture.md) | System Architecture | `procnto` Split, Send-Receive-Reply, 256 Priorities, ISTs, Typed/Shared Memory, `fs-qnx6.so`, HAM/Guardian |
| [ch03](chapters/ch03-os-components-operations.md) | OS Components & Operations | `mkifs` & Boot Optimization, `syspage`/Callouts, `plms`, `io-sock`, `pci-server`, `smmuman`, QFS, SAT (`tracelogger`) |
| [ch04](chapters/ch04-graphics.md) | Graphics | Screen Client/Server, Command Batching, Streams/Windows, `graphics.conf`, `wfdcfg`, `wfd-server`, `libcapture`, Gestures |
| [ch05](chapters/ch05-programming.md) | Programming | Native IPC & IOVs, 4-Layer Resource Manager Stack, Thread Pools, Unblocking/Combine Messages, ISTs, `procmgr_ability` |
| [ch06](chapters/ch06-system-security-guide.md) | System Security Guide | `secpolgenerate`/`compile`/`push`, `procmgr` Abilities, Pathtrust & QTD, Hardened `/proc`, `_FORTIFY_SOURCE=2`, RELRO/PAC |
| [ch07](chapters/ch07-utilities-libraries.md) | Utilities & Libraries | `pidin`, `slog2info`, `on`, `slay`, `hogs`, `qcc`, `devctl()`/`ioctl()`, `libintrospection`, `libjson`, `libqcrypto`, `libqh`, PAM, GPIO/SPI |
| [ch08](chapters/ch08-migrating-to-qnx-os-8-0.md) | Migrating to QNX OS 8.0 | SDP 7.1 -> 8.0 & 8.0.x Deltas, Tickless Kernel & ISTs, `io-pkt` -> `io-sock`, `rcvid_t`, GCC 12.x, BSP Migration |

## Topic Index

- **Abilities (`procmgr_ability`, `PROCMGR_AID_*`)** → ch05, ch06, ch07, ch08
- **ASLR, Full RELRO & `_FORTIFY_SOURCE=2`** → ch06, ch08
- **Boot Optimization (`mkifs`, IPL, `startup-*`, `waitfor`)** → ch03
- **C Library (`errno`, `_r` calls, `MsgSend*`, `ThreadCtl`)** → ch02, ch05, ch07
- **Combine Messages & `ctp->size` Validation** → ch02, ch05, ch06
- **`devctl()` / `ioctl()` & `__DIO*` 16 KB Ceiling** → ch07, ch08
- **Diagnostics (`pidin`, `slog2info`, `hogs`, `top`, `slay`)** → ch03, ch06, ch07
- **Filesystems (`fs-qnx6.so`, `mkefs`, `fs-qcfs.so`, `qtsafefsd`)** → ch02, ch03, ch06, ch08
- **GPIO & SPI Frameworks (`libgpio`, `io-spi`)** → ch07
- **Graphics (`screen`, `graphics.conf`, `wfd-server`, `libcapture`, Gestures)** → ch04, ch08
- **High Availability (`ham`, Guardian, `plms`)** → ch02, ch03
- **Interrupt Service Threads (ISTs: `InterruptAttachThread`/`Event`)** → ch02, ch05, ch08
- **Introspection API (`libintrospection`) & QNX Helpers (`libqh`)** → ch07
- **`io-sock` Networking (`mods-*`, `devs-*`, `sysctl`, `if_up`, `dhcpcd`)** → ch02, ch03, ch08
- **JSON (`libjson`) & Cryptography (`libqcrypto`, `devcrypto`)** → ch06, ch07, ch08
- **Migration (SDP 7.1 -> 8.0, 8.0.2, 8.0.3, GCC 12.x)** → ch08
- **PAM (`/etc/pam.d/*`) & WPA Control (`libwpactrl`)** → ch07
- **Pathtrust (`procnto -qt`) & QNX Trusted Disk (QTD)** → ch06
- **PCI Server (`pci-server`, `PCI_HW_MODULE`) & SMMUMAN (`smmuman`)** → ch03, ch06
- **Process Creation (`posix_spawn` vs. `fork`), Clusters & Runmasks** → ch02, ch05, ch08
- **Quickstart (`qnxsdp-env`, `mkqnximage`, `qcc`, VS Code Toolkit)** → ch01
- **Resource Managers (`iofunc`, `resmgr`, `dispatch`, `thread_pool`)** → ch02, ch05, ch06
- **Scheduling (256 Priorities, `FIFO`, `RR`, `Sporadic`, Priority Inheritance)** → ch02, ch05
- **Security Policies (`secpolgenerate`, `secpolcompile`, `secpolpush`)** → ch06, ch07, ch08
- **Shared & Typed Memory (`shm_open`, `mmap`, `asinfo`, `pmap`)** → ch02, ch04
- **System Analysis Toolkit (`procnto-smp-instr`, `tracelogger`, `traceprinter`)** → ch02, ch03, ch07

## Supporting Files

- [glossary.md](glossary.md) — alphabetical definitions of QNX SDP 8.0 terms and tools
- [patterns.md](patterns.md) — recurring architectural and implementation patterns with trade-offs
- [cheatsheet.md](cheatsheet.md) — quick reference tables and decision rules

---

## Scope & Limits

This skill synthesizes the QNX Software Development Platform 8.0 documentation set spanning `5,342` clean HTML sections (`8,422` PDF pages across `8` top-level guides). `330` source images/diagrams embedded in the HTML pages were not read during text extraction. For target-specific hardware addresses, register layouts, and host OS minor-version matrices, combine this skill with your board's BSP documentation and QNX SDP 8.0 Release Notes.
