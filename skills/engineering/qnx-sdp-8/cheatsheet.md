# Practitioner Cheatsheet — QNX SDP 8.0

High-density decision rules, defaults, trade-off tables, and smells for building, securing, and debugging QNX OS 8.0 systems.

## 1. Decision Rules ("When X, do Y")

- **Host & setup**: Provision an x86 Windows or Linux host (macOS and ARM hosts are unsupported); run `qnxsdp-env.bat` or `source qnxsdp-env.sh` in every new terminal before `qcc` or `mkqnximage` (Ch 1).
- **Process creation**: Prefer `posix_spawn()` / `spawn()` over `fork()`; never call `fork()` in a multithreaded process unless guarded by `pthread_atfork()` or `forksafe_mutex_*()` (Ch 2, Ch 5).
- **Timeouts & IPC**: Always arm blocking timeouts atomically via `TimerTimeout()` instead of `alarm()` + blocking call; use `MsgDeliverEvent()` (with `MsgRegisterEvent()`) for server-to-client callbacks instead of reversing the send hierarchy (Ch 2, Ch 5).
- **Interrupts**: Replace discontinued ISRs (`InterruptAttach()`) with dedicated ISTs (`InterruptAttachThread()` + `InterruptWait(_NTO_INTR_WAIT_FLAGS_UNMASK, NULL)`) or `InterruptAttachEvent()` + `InterruptUnmask()` (Ch 2, Ch 5, Ch 8).
- **Connections & channels**: Always pass `_NTO_SIDE_CHANNEL` to `ConnectAttach()` for IPC connections; when using `_NTO_CHF_DISCONNECT`, always call `ConnectDetach(scoid)` on `_PULSE_CODE_DISCONNECT` (Ch 7).
- **Resource manager headers & structs**: Define `THREAD_POOL_PARAM_T` / `IOFUNC_ATTR_T` / `IOFUNC_OCB_T`, place `iofunc_*_t` as the **first** member of wrapper structs, and `#include <sys/iofunc.h>` before `<sys/resmgr.h>` and `<sys/dispatch.h>` (Ch 5).
- **Resource manager validation**: Check `ctp->size` (not `ctp->info.msglen`), validate `msg->i.nbytes` against `ctp->info.srcmsglen - ctp->offset - sizeof(msg->i)`, fetch payloads with `resmgr_msgget()`, ignore `msg->i.combine_len` for security, and save 64-bit `rcvid_t` (never `int`) for async `MsgReply()` (Ch 5, Ch 6, Ch 8).
- **Security & policies**: Attach drivers with `secpol_resmgr_attach()`, drop privileges with `secpol_transition_type(NULL, NULL, 0)`, fetch `/dev/secpolgenerate/policy` via `sftp`/`ssh cat` (never `scp`), and compile with `-D_FORTIFY_SOURCE=2` at `-O2`/`-Os` (Ch 6, Ch 8).
- **Boot & peripherals**: Start `dim` before `pci-server`, start `smmuman` before any DMA driver, set `PCI_HW_MODULE` in every `libpci` client env, redirect `reopen /dev/ser1` early (baud >= 115,200), and synchronize `io-sock` NICs with `if_up -p <iface>` instead of `waitfor` (Ch 3, Ch 8).
- **Graphics**: Set `SCREEN_PROPERTY_USAGE` before creating buffers, re-query `SCREEN_PROPERTY_RENDER_BUFFERS` inside every render loop, flush with `screen_flush_context(ctx, SCREEN_WAIT_IDLE)` when debugging setters, and call `capture_destroy_context()` before exit (Ch 4).

## 2. Architecture & Component Selection Matrix

| Decision | Option A | Option B | Choose A When | Choose B When |
|---|---|---|---|---|
| **Process monitor** | `ham` + Guardian | `plms` (QPLMS) | Processes self-attach (`ham_attach()`) and need C-coded multistage recovery (Ch 3) | Safety-certified declarative DAG launch with `DSS` reboot is required (Ch 3) |
| **Privilege control** | `secpol` (`on -T`) | `procmgr_ability()` | Shipping production images with auditable path/channel/ability policy (Ch 6, Ch 7) | Policy-free dev fallback or runtime drop when no `secpol.bin` exists (Ch 5, Ch 6) |
| **Crypto API** | `libqcrypto` | `/dev/crypto` (`devcr`) | Writing any new QNX app needing tag-routed OpenSSL 3 / Certicom plugins (Ch 7, Ch 8) | Maintaining legacy OpenBSD `ioctl()` crypto code only (Ch 7) |
| **Screen target** | `window` + `MAILBOX` `stream` | `wfd-server` | Standard composited or fullscreen-bypass UI and live video pipelines (Ch 4) | Safety-critical direct WFD clients need isolated display pipelines (Ch 4) |
| **Target profiling** | `top` / `pidin` | `tracelogger` + SAT | Quick live CPU%, thread states, and memory map snapshots (Ch 7) | Exact multicore causality, IPC timing, or boot-gap analysis (Ch 3, Ch 7) |
| **Flash / RO FS** | `mkefs` (FFS3) / `fs-qnx6.so` | `mkqfs qtsafefs` / `qtd` | Writable NOR flash or power-safe COW storage (Ch 2, Ch 3) | Cryptographically integrity-verified read-only safety/trusted roots (Ch 3, Ch 6) |

## 3. Critical Thresholds, Ranges & Defaults

| Parameter / Limit | Value / Rule | Notes |
|---|---|---|
| **Priority levels** | `0` idle; `1..62` unprivileged (default `-P 63`); `63..253` privileged; `254` clock IST; `255` IPI IST | `PROCMGR_AID_PRIORITY` required for `priority..253` (Ch 2, Ch 8) |
| **Round-robin timeslice** | `4 ×` clock period | Queried via `sched_rr_get_interval()` (Ch 2, Ch 5) |
| **Timers per clock tick** | Max `50` (`25` `MON`, then `TOD`, then leftover `MON`) | `TimerTimeout()` avoids `alarm()` preemption race (Ch 2) |
| **Custom `MsgSend` types** | Must be `> _IO_MAX` (`511`) | Reject unknown types with `MsgError(rcvid, ENOSYS)` (Ch 5) |
| **`devctl()`/`ioctl()` payload** | Struct `< 2^14` (`16 KB`) | Larger structs corrupt top 2 direction bits; use `devctlv()` (Ch 7) |
| **Pulse / IOV limits** | Pulse: 8-bit `code` + 64-bit data; IOV: up to `524288` parts (`<= SSIZE_MAX`) | Nonblocking async signaling primitives (Ch 2, Ch 5) |
| **SAT trace ring buffer** | `16 KB` per CPU (`1011` × 16-byte `traceevent_t` slots) | Clear persistent filters with `_NTO_TRACE_DELALLCLASSES` first (Ch 3) |
| **Flash `spare_blocks`** | Odd count (`1` or `3`); never `0` or even | Reclaim runs two blocks at a time in `mkefs` (Ch 3) |
| **`io-blk.so` cache / `vnode`** | Cache `64M–128M` (default `2M+2%`); default `thread=8`, `vnode=1024` | Raise `vnode` for stat-heavy scans; `dirgest` ~64 B/entry (Ch 3) |
| **`io-sock` default priority** | `21` (`qnx.priority`) | Match client priority to avoid preemption churn (Ch 3, Ch 8) |
| **`secpolgenerate -t` slots** | `2 × services + 20` (e.g., `-t 100`) | Reserve enough type IDs for `<type>__run` transitions (Ch 6) |

## 4. Return-Value & Diagnostics Quick Reference

- **`devctl()`**: returns `EOK` on success or positive `errno` directly (never check `== -1`) (Ch 7).
- **`ioctl()` / `MsgSend()` / `MsgReply()`**: `ioctl()`/`MsgSend()` return `-1` + `errno`; `MsgReply()` only documents `-1` on failure (never check `== EOK`); `_r` twins (`MsgSend_r()`) return `-errno` without touching `errno` (Ch 7).
- **Tells & Smells**:
  - `iofunc/read` or `iofunc/exec` in `secpolgenerate/policy` -> fix file ownership, GIDs, or ACLs instead of keeping bypass abilities (Ch 6).
  - `hogs` `SYS%` > 100% on SMP -> expected (sums to `cores × 100%`); switch to `top` (Ch 7).
  - `slay -uv proc` failing -> `slay` rejects combined option tokens; pass `slay -u -v proc` (Ch 7).
  - `PAM_SYSTEM_ERR` in `pam_start()` -> `/etc/pam.d/<service>` is missing one of `auth`, `account`, `session`, or `password` (Ch 7).
  - Unconditional `chkqnx6fs` failing after 8.0.3 upgrade -> `fs-qnx6.so` compatibility marker from active UDS socket files (Ch 8).
  - `[uid=0] [gid=0]` in `.bld` -> invalid `mkifs` syntax; merge into `[uid=0 gid=0]` (Ch 3).
  - `qconn`, `pdebug`, `plmsctrl`, `io-sock-diag`, `procnto -m~r`, or `/tmp=/dev/shmem` -> dev-only artifacts; strip before shipping production images (Ch 3, Ch 6).
