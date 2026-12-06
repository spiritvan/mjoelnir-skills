# Chapter 8: Migrating to QNX OS 8.0

## Core Idea
Migrating from QNX SDP 7.1 to QNX SDP 8.0 requires rebuilding every binary and adapting BSPs, drivers, buildfiles, and applications to a tickless kernel, event/thread-based interrupt handling, the `io-sock` networking stack, centralized security policies, and the GCC 12.x toolchain. If your baseline is QNX SDP 7.0 or earlier, migrate to QNX SDP 7.1 first, then move to SDP 8.0; when upgrading across 8.0.x minor releases, also apply the 8.0.2 (`mkqnximage` `/system/bin`) and 8.0.3 (`fs-qnx6.so` socket markers, UDS writable filesystems, Dynamic Interrupt Manager) deltas.

## Frameworks Introduced
- **Four-Area Migration Assessment**: Plan the move around BSP updates, GCC 12.x compiler errors, discontinued items, and new security features before modifying code.
- **Tickless Per-Core Kernel Model**: `procnto` runs tickless with per-CPU hardware timers firing on demand; system clocks report hardware-level granularity, `SIGDOOM` flags unrecoverable resource exhaustion, and ISRs are replaced by Interrupt Service Threads (`InterruptAttachThread()`) or events (`InterruptAttachEvent()`).
- **Modular `io-sock` Networking Stack**: Replaces `io-pkt` (`devnp-*`) with `io-sock` (`mods-*` bus/PHY modules + `devs-*` drivers), FreeBSD-derived socket semantics, `sysctl`-based startup tuning, `dhcpcd`, and `if_up` interface synchronization.
- **Centralized Security Policy Model**: Prefers declarative security policies (`secpolgenerate`, `secpol_resmgr_attach()`, `secpol/ids.h`, and `qnx.sec.droproot`) over hard-coded `procmgr_ability()` calls and post-launch `chmod`/`chown` races.

## Key Concepts
- **No Binary Compatibility**: Remove SDP 7.1 binaries in `prebuilt/aarch64le`, `prebuilt/x86_64`, `install/aarch64le`, and `install/x86_64`; recompile everything for SDP 8.0.
- **Interrupts Without ISRs**: Remove `InterruptAttach()`, `InterruptAttachArray()`, `InterruptHookIdle2()`, and `InterruptHookTrace()`. Use `InterruptAttachThread()` for ISTs or `InterruptAttachEvent()` / `InterruptAttachEventPriority()` with `InterruptUnmask()` after each event. Grant `PROCMGR_AID_INTERRUPT` (`interrupt` in policies) and drop `PROCMGR_AID_INTERRUPTEVENT`.
- **Kernel & IPC Changes**:
  - `procnto` is superlocked by default (drop `-m` superlocking options), ignores `-n` lazy stack allocation, reserves priority `255` for IPIs and `254` by default for the clock IST (configurable via `-C`), and rejects runtime `ClockPeriod()`.
  - `procmgr_ability()` calls on locked abilities succeed by default (pass `-b~l` to revert); `PROCMGR_AID_XTHREAD_THREADCTL` is discontinued.
  - Replace obsolete `qtime::nsec` with `clock_gettime_ns()`, `clock_gettime_mon_ns()`, `clock_gettime_rt_ns()`, or `_syspage_time(CLOCK_MONOTONIC)`.
  - High-resolution timers (HRTs) take precedence over standard timers firing simultaneously; software timers fire on the core where they were armed.
  - Capture trace events by binding a thread per CPU calling `TraceEvent(_NTO_TRACE_WAITBUFFER)`; only the `TRACE` ability is required.
  - Pass pre-allocated stacks to `ThreadCreate()`. Remove `libmq`, `MsgKeyData()`, persistent threads, and unregistered cross-process events (`_NTO_COF_UNREGEVENTS`, `procnto-* -U`).
  - Store receive IDs as 64-bit signed `rcvid_t` (never `int`), especially in `io_funcs.unblock` save-and-compare paths.
  - Match thread runmasks to boot-defined clusters (all-CPU, per-CPU, or startup `-c` clusters) and update runmasks/inherit masks only on the active thread.
  - Initialize shared mutexes, semaphores, condvars, barriers, and rwlocks explicitly with `PTHREAD_PROCESS_SHARED` in shared memory. Replace `pthread_rwlockattr_getclock()` / `setclock()` with `pthread_rwlock_clockrdlock()` / `clockwrlock()`.
- **Networking (`io-pkt` → `io-sock` & 7.1 `io-sock` → 8.0 `io-sock`)**:
  - Link `libsocket.so` (`libsocket.a` is gone) and include prerequisite headers explicitly (e.g., `net/if.h` for `in_var.h`, `sys/types.h` for `if_dl.h`).
  - Remove `path_to_libsocket` from `LIBVPATH` and `path_to_io-sock` from `EXTRA_INCVPATH`.
  - Load `io-sock` bus/PHY modules explicitly via `-m` (`ignore_usb`, `ignore_pci`, `ignore_phy` are now default) and pass FDT via the system page (`-m fdt`, replacing `dtb=path`).
  - Use four-part IPv4 addresses in `/etc/hosts` (no `127.1` shorthand), ship the `io-sock` `/etc/protocols`, and update RAW IP packet code because `io-sock` converts `ip_len` and `ip_off` from host to network byte order.
  - Expect FreeBSD socket behavior: `accept()` on locally closed sockets and `connect()` after `shutdown()` return `EINTR` (replacing `ECONNABORTED` and `EISCONN`); `LOCAL_CREDS` and `SCM_CREDS` follow FreeBSD `unix(4)`.
  - Disable Plug and Play via `sysctl` (`qnx.pnp.pci=0`, `qnx.pnp.ofw=0`, `qnx.pnp.usb=0`) only when running multiple stacks across NICs of the same type.
  - For PTP hardware drivers (8.0.1+), migrate to `qnx/ptp/ptp_mod.h`, `ptp_*()`, `ptp_ioctl()`, `struct ptp_comp`, `struct ptp_time` (`int64_t sec`), and `struct ptp_tstmp`; drop `PTP_GET_TX_TIMESTAMP` and `PTP_GET_RX_TIMESTAMP`.
  - Replace discontinued `telnet`, `ftp`, `inetd`, `dhclient`, `autoipd`, and `rtsold` with `sshd`/`ssh`/`scp` + PAM and `dhcpcd` (backed by `toybox` utilities `cat`, `chmod`, `mkdir`, `printf`, `rm` plus `/var/db` and `/var/run`).
- **Security, Filesystems, Toolchain & UI**:
  - Migrate to OpenSSL 3.0/3.5 (`qcrypto-openssl-3.so` for 3.0 only), drop `sandbox` for POSIX permissions/ACLs/chroot, remove `random -i`/`-p` and `devr-drng.so`, and watch for stricter `_FORTIFY_SOURCE=2` checks (disables `%n` in formatted I/O).
  - Replace `devb-*`/`mount -o` `mntperms`/`mntuid`/`mntgid` with `dperms=`, `fperms=`, `perms=`, `uid=`, `gid=` (non-POSIX/partitions/block/QTD) or mountpoint `chmod`/`chown`/buildfile attributes (`qnx6fs`, `ext2fs`, `qcfs`, `squashfs`).
  - Enable `toybox` links in buildfiles, include `mount_ifs` when calling `mount` on an in-memory IFS (`mount_ifs -b` is deprecated), and remove `[data=c]`.
  - Fix GCC 12.x unsuppressible errors (e.g., duplicate globals), drop `-auxbase`, replace `-lang-c++` with `-x c++`, link `libfsnotify.so` for `inotify_*`, replace `itoa()`/`*toa()` and `_smalloc()`/`_sfree()`, move C++ to C++17/C++20 with `libc++`, and drop `CheckedPtr` (`librcheck`) and `_malloc_stats`.
  - Update `graphics.conf` to integer displays (`begin display 1`), `usage = gles2blt`, and `SCREEN_USAGE_OPENGL_ES2`/`ES3`; switch to `SCREEN_PROPERTY_CHROMATICITY_COORDS`, `SCREEN_EVENT_CREATE`/`CLOSE`, `/dev/screen/command` (`drop_privileges`), FreeType 2.x, `libOpenGL.so` (replaces `LibCL.so`), and remove audio (`io-audio`, `deva-*`). Update I2C `devctl()` calls to `DCMD_I2C_SEND`/`RECV`.
- **8.0.2 & 8.0.3 Deltas**:
  - **8.0.2**: `mkqnximage` moves executables from `/system/xbin` to `/system/bin`.
  - **8.0.3**: `fs-qnx6.so` supports UNIX domain sockets and sets an on-disk compatibility marker while socket files exist; `io-sock` UDS requires a writable Power-Safe, Ext2, or FFS3 filesystem; Dynamic Interrupt Manager (DIM) balances `io-sock` IRQs across CPUs.

## Mental Models
- **Tickless Event-Driven Kernel**: Think of SDP 8.0 as removing CPU 0's periodic heartbeat and ISR callbacks inside kernel context—time advances continuously at hardware resolution, and interrupt work executes as scheduled threads/events under explicit abilities and cluster runmasks.
- **Explicit Dependency Assembly**: Nothing is implicitly bundled anymore. Bus scanning in `io-sock` requires explicit `-m` modules, headers require explicit prerequisites, `libsocket` is dynamic, `toybox` commands need explicit buildfile links, and security permissions belong in an auditable policy rather than driver code.

## Anti-patterns
- **Polling `/dev/socket` or `/dev/io-sock/...` with `waitfor`**: `waitfor` is unreliable for network interface readiness; use `if_up -p <iface>` before `ifconfig` or let `dhcpcd -bqq` manage interfaces.
- **Using `waitfor` + `chmod`/`chown`/`setfacl` on Driver Nodes**: Produces a startup race condition after the resource manager begins listening; replace `resmgr_attach()` with `secpol_resmgr_attach()`.
- **Unconditional `chkqnx6fs` at Boot Across Upgrades**: Fails when a newer `fs-qnx6.so` has modified the filesystem with new compatibility markers; avoid unconditional boot checks and delete socket files before unmounting if mounting on pre-8.0.3 targets.
- **Comparing Saved `int` Receive IDs to `ctp->rcvid`**: Truncates 64-bit `rcvid_t` values and breaks `io_funcs.unblock` matching.
- **Catching `SIGDOOM` or Leaving 32-bit/7.1 Prebuilts**: `SIGDOOM` cannot be caught because resources are already exhausted; SDP 7.1 prebuilts will not execute on QNX OS 8.0.

## Code Examples
Cross-version `rcvid_t` compatibility guard for code targeting both SDP 7.1 and SDP 8.0:
```c
#ifndef __RCVID_T_SIZE
typedef int rcvid_t;
#endif
```

Startup and interface bring-up with `io-sock`, FDT, and `if_up`:
```sh
io-sock -m fdt -m phy -m phy_fdt -d ffec -m pci -d em -d igc -d ix -d re -m usb -d axe \
    -d axge -d cdce -d smsc -d ure
if_up -p em0
ifconfig em0 192.0.2.1/24
```

`mkqnximage` snippet macro supporting both pre-8.0.2 (`xbin`) and 8.0.2+ (`bin`) in `local/snippets/definitions.custom`:
```c
#ifndef __BIN_PATH__
#define __BIN_PATH__ xbin
#endif
```

OpenSSL 3.0 `qcrypto` configuration in buildfile `/etc/qcrypto.conf` and FreeType 2 `common.mk` include:
```text
[uid=0 gid=0 perms=0644] /etc/qcrypto.conf = {
openssl-3 tags=*
}
```
```makefile
EXTRA_INCVPATH += $(addsuffix /freetype2,$(USE_ROOT_INCLUDE))
```

## Reference Tables
| Legacy (SDP 7.1 / 8.0.x) | SDP 8.0 Replacement | Area |
| :--- | :--- | :--- |
| `InterruptAttach()`, `InterruptAttachArray()` | `InterruptAttachThread()` or `InterruptAttachEvent()` + `InterruptUnmask()` | Kernel |
| `ClockPeriod()` | `procnto-smp-instr -C` | Kernel |
| `qtime::nsec` | `clock_gettime_ns()`, `clock_gettime_mon_ns()`, `clock_gettime_rt_ns()` | Kernel |
| `int` receive ID, `MsgKeyData()`, `libmq` | `rcvid_t` (64-bit), removed, kernel message queues | Kernel / IPC |
| `pthread_rwlockattr_getclock()` / `setclock()` | `pthread_rwlock_clockrdlock()` / `clockwrlock()` | Kernel / POSIX |
| `devnp-*`, `libsocket.a` | `devs-*` + `mods-*`, `libsocket.so` | Networking |
| `timer_pulse_prio` / `taskq_pulse_prio` / `isr_pulse_prio` | `qnx.priority` (`sysctl`) | `io-sock` |
| `netisr_threads` / `usb_stack` / `iolevel` | `net.isr.maxthreads` / `qnx.usb_stack_path` / `qnx.iolevel` | `io-sock` |
| `npnp_pci` / `npnp_ofw` / `npnp_usb` | `qnx.pnp.pci=0` / `qnx.pnp.ofw=0` / `qnx.pnp.usb=0` | `io-sock` |
| `resmgr_attach()`, `login.h`, `qcrypto-openssl.so` | `secpol_resmgr_attach()`, `secpol/ids.h`, `qcrypto-openssl-3.so` | Security |
| `mntperms`, `mntuid`, `mntgid` | `dperms=`, `fperms=`, `perms=`, `uid=`, `gid=` or `chmod`/`chown` | Filesystems |
| `itoa()`–`ulltoa()`, `_smalloc()`–`_sfree()`, `inotify_*` in `libc` | `snprintf()`, removed, `libfsnotify.so` | C / Toolchain |
| `begin display hdmi`, `usage = gles2`, `LibCL.so` | `begin display 1`, `usage = gles2blt`, `libOpenGL.so` | Graphics |
| `DCMD_I2C_SET_SLAVE_ADDR` / `MASTER_SEND` / `MASTER_RECV` | `DCMD_I2C_SEND` / `DCMD_I2C_RECV` (`i2c_send_t` / `i2c_recv_t`) | BSP / I2C |

## Worked Example
**Migrating the NXP I.MX8 QuadMax BSP from QNX SDP 7.1 to 8.0**:
1. **Baseline & Prebuilts**: Compare your SDP 7.1 NXP I.MX8 QuadMax BSP against the closest SDP 8.0 BSP. Delete incompatible 7.1 binaries in `prebuilt/aarch64le`, `prebuilt/x86_64`, `install/aarch64le`, and `install/x86_64`, and request updated `devu-hcd-ehci-mx28.so`, `devu-hcd-imx8-xhci.so`, and `libcam.so` from QNX.
2. **Startup, IPL & Serial**: Add FDT loading in IPL and update the startup library. In `hardware/startup/boards/soc/board_name/main.c`, call `hypervisor_init(0);` after `alloc_ram()`. In AArch64 `hardware/startup/boards/common.mk`, add `LIBS += fdt`. Update the buildfile startup command to pass FDT into `asinfo` (`startup-imx8x-qm-cpu-mek -s -W -u reg`) and configure `devc-sermx8` for event mode (`devc-sermx8 -e -F -S -u 1 -i0 -c80000000 0x5A060000,257`).
3. **Buildfile, Networking & Security**: Replace `devnp-*` drivers with `io-sock` modules/drivers (`mods-fdt.so`, `mods-pci.so`, `mods-usb.so`, `mods-phy.so`, `mods-phy_fdt.so`, `devs-*`), `pci_hw-nxp-imx8-cpu.so` + `/etc/system/config/pci/pci_hw-imx8-cpu.conf`, `libsocket.so`, `libpci.so`, `libusbdci.so`, `libfdt.so`, `libexpat.so`, `libxo.so`, and `dhcpcd` + `toybox` helpers (`cat`, `chmod`, `mkdir`, `printf`, `rm`). Strip `telnet`, `ftp`, `inetd`, `dhclient`, `autoipd`, `rtsold`, `[data=c]`, `io-audio`, and `deva-*`; add `sshd`/`ssh`/`scp` with PAM and `/etc/qcrypto.conf` (`openssl-3 tags=*`).
4. **Drivers & GCC 12.x Fixes**:
   - Switch `login` to `secpol` in `.mk` files and `login.h` to `secpol/ids.h` in `support/wdtkick-sc`, `support/sc-imx8`, `devc/sermx8`, `can/mx7x`, `i2c/imx8`, `devb`, and `dvfsmgr`.
   - Convert ISRs (`InterruptAttach()`) to `InterruptAttachEvent()` + `InterruptUnmask()` in `can/mx7x`, `i2c/imx8`, `flash/boards/flexspi-imx8`, `spi/imx8lpspi`, and `seco-imx8`; rebuild EDMA for SPI.
   - In `dvfsmgr/aarch64/imx8x.le/dvfs_core.c`, replace `cpu_info.qtp->nsec` with `_syspage_time(CLOCK_MONOTONIC)` and mark `UserParm` `extern` in `dvfs.h` to fix the GCC 12.x multiple-declaration error.
   - In `rtc`, remove `src/utils/r/rtc/nto/clk_net.c`, `NET_CLOCK_IDX`, and `net` usage in `qnxrtc.c` to clear discontinued Qnet/`qtime::nsec` references.

## Key Takeaways
- Recompile every binary for QNX OS 8.0 and upgrade 7.0 or earlier baselines to 7.1 first.
- Replace ISRs with ISTs (`InterruptAttachThread()`) or event handlers (`InterruptAttachEvent()`) and remove obsolete `qtime::nsec` and 32-bit `rcvid` assumptions.
- Migrate `io-pkt` to modular `io-sock`, switch from `waitfor` to `if_up`/`dhcpcd`, and move tuning flags to `sysctl`.
- Adopt security policies (`secpol_resmgr_attach()`, `secpolgenerate`, `qnx.sec.droproot`) and watch for GCC 12.x errors, `_FORTIFY_SOURCE=2`, and `fs-qnx6.so` compatibility markers in 8.0.3.

## Connects To
- **Ch 2 (System Architecture)** & **Ch 5 (Programming)**: Tickless `procnto`, ISTs vs. ISRs, 64-bit `rcvid_t`, kernel message queues (`libmq` removal), cluster runmasks, and `PTHREAD_PROCESS_SHARED`.
- **Ch 3 (OS Components & Operations)**: `io-sock` module architecture, `sysctl` privilege drop (`qnx.sec.droproot`), Power-Safe `fs-qnx6.so` compatibility markers, `toybox`, and FDT startup (`-u reg`).
- **Ch 4 (Graphics)**: Integer display IDs (`begin display 1`), `gles2blt`, `SCREEN_EVENT_CREATE`/`CLOSE`, and `libOpenGL.so`.
- **Ch 6 (System Security Guide)**: `secpol_resmgr_attach()`, `secpolgenerate`, and `_FORTIFY_SOURCE=2`.
