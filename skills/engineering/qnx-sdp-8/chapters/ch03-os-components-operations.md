# Chapter 3: OS Components & Operations

## Core Idea
QNX SDP 8.0 separates hardware bring-up, process lifecycle, networking, PCI enumeration, DMA containment, integrity-verified filesystems, and kernel tracing into isolated user-space resource managers and build-time image pipelines around the `procnto-smp-instr` microkernel. Because drivers and services execute outside kernel space with MMU protection, operational decisions center on what goes into the bootable Image Filesystem (IFS) versus secondary storage, how subsystems initialize without serializing on polling loops or slow UART debug output, and how failures are contained, monitored, and traced in production.

## Frameworks Introduced
- **Boot & Embedded Image Pipeline**: Progressive abstraction from PLL/reset vector -> Initial Program Loader (IPL) or U-Boot/BIOS/UEFI -> uncompressed `startup-*` program (initializes hardware, kernel callouts, and read-only `syspage`) -> `procnto-smp-instr` -> buildfile `.script` -> System Launch and Monitor (`slm`) or `plms`.
- **Two-Stage & Reloadable IFS Strategy**: Minimal primary IFS (kernel, `libc.so`, UART/display/flash drivers) paired with a secondary IFS or external filesystem (`mkefs`, Power-Safe `fs-qnx6.so`), plus SDRAM self-refresh IFS restoration (`startup-* -I` / `-i`).
- **Process Lifecycle & HA Frameworks**:
  - **High Availability Framework (`ham`)**: Self-monitoring `ham`/Guardian shared-memory pair organized as Entities -> Conditions -> Actions (`CONDDEATH`, `CONDHBEATMISSEDHIGH`, `ham_action_restart()`, `ham_action_execute()`) exposed via `/proc/ham`.
  - **QNX Process Launch and Monitor Service (QPLMS / `plms`)**: Safety-certified DAG-driven process launcher and monitor (`plms`, `libplms`, `plmsctrl`) configured declaratively via config files rather than C API calls.
- **High-Performance Networking (`io-sock`)**: FreeBSD-derived user-space network manager supporting dynamic `devs-*`/`mods-*` drivers, Packet Filter (`pf` via `pfctl`), multi-stack isolation (`prefix=`), Dynamic Interrupt Manager (`dim`), and `iflib` RSS queue scaling.
- **Subsystem Isolation & Safety Services**:
  - **PCI Server (`pci-server`)**: Modular PCI/PCIe enumeration, shared-memory `pci_db` lookups, capability DLLs (`pci_cap-*`, `pcie_xcap-*`), and BDF partitioning/segmentation.
  - **SMMUMAN (`smmuman`)**: Hardware IOMMU/SMMU (`smmu-vtd.so`, `smmu-armsmmu.so`, `smmu-armsmmuv3.so`) and hypervisor guest (`vdev-smmu`) DMA spatial isolation.
  - **QNX Filesystem for Safety (`qtsafefsd` + `mkqfs`)**: Standalone read-only Merkle-tree integrity-checked filesystem with cryptographic signatures and anti-rollback protection.
  - **Device Publishers (`usblauncher_otg`)**: USB rule matching (Lua), driver launching, and RMPS object publishing (`/usb/launcher/{device,command,driver,mount}/`).
- **System Analysis Toolkit (SAT)**: Instrumented microkernel (`procnto-smp-instr`), per-CPU 16 KB kernel ring buffers, `tracelogger`, `TraceEvent()`, and `traceprinter` / `libtraceparser`.

## Key Concepts
- **OS Image Buildfiles & `mkifs`**: Buildfiles combine a `[virtual=arch,format]` `.boot` inline file, a `[+script]` `.script` file, and target file mappings. By default `mkifs` places files in `/proc/boot`; use `target_path=host_path` to place elsewhere, `[autoso=add]` + `[+autolink]` to pull shared libraries, and `[cpu=N]` to pin processes to a core.
- **Boot Optimization Levers**:
  - Enable caches in the IPL; pad IPL to a fixed size and jump directly rather than scanning flash; skip checksums on single-image targets.
  - Redirect `stdin`/`stdout`/`stderr` away from `/dev/text` as early as possible (`waitfor /dev/ser1`, `reopen /dev/ser1`) because kernel debug callouts disable interrupts while polling slow UART FIFOs. Never run the console below 115,200 bps if debug output is active.
  - Reorder `waitfor` calls in `.script` so drivers initializing hardware in parallel overlap their 100 ms `stat()` polling intervals with useful driver loads.
- **System Page (`syspage`) & Kernel Callouts**: `startup-*` populates `syspage_entry` (`asinfo`, `hwinfo`, `cpuinfo`, `cacheattr`, `qtime`, `intrinfo`, `callout`, `smp`) and copies position-independent assembly kernel callouts (`callout_debug_*`, `callout_interrupt_*`, `callout_reboot_*`, `callout_cache_*`) inline before freeing startup memory.
- **Flash Filesystems (`mkefs` & `flashctl`)**: Always specify an odd number of `spare_blocks` (1 or 3) in `mkefs` buildfiles because QNX allocates and reclaims flash blocks two at a time; setting `spare_blocks=0` prevents reclaim and fills the device.
- **HAM vs. QPLMS (`plms`)**: Use `ham` when existing processes must self-attach or attach externally by PID (`ham_attach()`) and execute multistage C-programmed recovery; use `plms` when launching a dependency DAG with declarative recovery (`repair="RESTART"`, `max_tries`, `DSS` reboot via `sysmgr_reboot()`). Note that `hamctrl` is supported in production whereas `plmsctrl` is strictly a development/debug tool.
- **`io-sock` Operations & Tuning**: Drop privileges post-init via `sysctl qnx.sec.transition=1` (with security policy) or `sysctl qnx.sec.droproot=uid:gid` (without). Match client thread priorities to `io-sock` (default 21) to avoid preemption churn. Tune `io-sock` startup by sizing `net.pf.states_hashsize` and `net.pf.source_nodes_hashsize` in a config file when PF is unused, and limit `dev.<drv>.<idx>.iflib.override_nrxqs`/`override_ntxqs` on high-core systems to avoid exhausting MSI-X vectors (`PCI_ERR_IRQ_NOT_AVAIL`).
- **PCI Server Access Model**: Every process using `libpci`—not just `pci-server`—must have `PCI_HW_MODULE` set or it triggers `SIGSEGV`. Reads bypass `pci-server` via the hardware module; configuration space writes serialize through `pci-server`. Use `PCI_MODULE_BLACKLIST` to suppress capability modules (such as MSI-X) per-driver or globally.
- **SMMUMAN Containment Boundary**: DMA devices have unrestricted physical memory access until `smmuman` programs the IOMMU/SMMU. Start `smmuman` before any DMA-capable driver, and never stop it at runtime (its Design Safe State is to exit, requiring system transition to DSS).
- **QFS (`mkqfs qtsafefs` / `qtsafefsd`)**: Cannot be mounted with `mount`; invoke `qtsafefsd` directly with a public key, optional `trusted`, and `rollback=<version>` mount options.
- **SAT Tracing Mechanics**: Each CPU has a ring of 16 KB buffers (1011 16-byte `traceevent_t` slots). Fast mode summarizes an event into 1 slot; wide mode (`tracelogger -w`) spans multiple slots (combine events) that may interlace across interrupts and are reassembled by `libtraceparser`. Kernel trace settings persist across runs—always reset filters (`_NTO_TRACE_DELALLCLASSES`, `_NTO_TRACE_CLRCLASSPID`, `_NTO_TRACE_CLRCLASSTID`) before configuring.

## Mental Models
- **Hardware Abstraction Ladder**: IPL (board/revision) -> `startup-*` (architecture/board) -> `procnto-smp-instr` + `syspage` + callouts (architecture-portable kernel) -> drivers/resource managers (isolated POSIX processes). Push hardware quirks as low as needed and keep everything above portable.
- **IFS as Cold-Copy Cost**: Everything in the primary IFS is copied serially from flash to RAM before `procnto-smp-instr` runs user processes. Treat every kilobyte in `.boot`/IFS as boot-latency currency; move non-essential binaries to a secondary IFS, `mkefs`, or `fs-qnx6.so` launched via `slm`/`plms`.
- **Two-Layer Memory Isolation**: The CPU MMU isolates processes via `procnto` page tables, while the IOMMU/SMMU isolates bus-mastering DMA devices via `smmuman`. Without both, a rogue DMA engine bypasses MMU protection.
- **SAT as System Movie vs. Debugger Snapshot**: A debugger (`pdebug`/`gdb`) freezes one process; SAT records cross-process scheduling, IPC (`MsgSendv`/`MsgReplyv`), and interrupt causality across all CPUs.

## Anti-patterns
- **Linking `/tmp=/dev/shmem` in production buildfiles**: `/dev/shmem` lacks full filesystem semantics (such as `mkdir`) and causes union-mount conflicts if another filesystem mounts `/tmp`. Use `devb-ram` or `devf-ram` in production.
- **Splitting buildfile attributes across brackets**: Writing `[uid=0] [gid=0] file1` is invalid `mkifs` syntax; combine them inside one bracket set (`[uid=0 gid=0 perms=0666] file1`).
- **Leaving `/dev/text` active or `-vvvv` enabled in production**: Unredirected `display_msg` and verbose kernel flags stall interrupts in polled UART loops. Start `devc-ser*`, call `reopen /dev/ser1`, and reduce `-v` flags.
- **Forgetting `&` on persistent services in `.script`**: Any foreground command in `.script` that does not exit halts the remaining boot script permanently.
- **Even or zero `spare_blocks` in `mkefs`**: `spare_blocks=0` disables flash garbage collection; even counts concentrate wear on specific blocks and shorten flash lifetime.
- **Mixing `io-sock` and `io-sock-diag` modules**: Diagnostic binaries (`io-sock-diag`, `devs-*-diag.so`) exchange extra invariant metadata; never mix them with non-diag binaries or ship `-diag` in production/benchmarks.
- **Running multiple `io-sock` stacks on OFW/PCI/USB with PnP enabled**: Without `sysctl qnx.pnp.<bus>=0` and explicit `qnxdev=` attachment, stacks race for devices or overwrite OFW state and crash.
- **Shipping `qconn`, `pdebug`, or `plmsctrl` in production**: `qconn` and `pdebug` run unauthenticated as root; `plmsctrl` is explicitly prohibited in production images.
- **Running `tracelogger` concurrently with IDE System Profiler or un-synchronized `ClockCycles()`**: Concurrent tracers collide on kernel ownership (`resource busy`), and unsynchronized multicore TSCs break IDE timeline reconstruction.

## Code Examples
### 1. Bootable AArch64 Buildfile (`mkifs`) with Bootstrap, Script, and Target Mappings
```text
[image=0x80200000]
[virtual=aarch64le,elf] .boot = {
    startup-honeycomb_lx2 -W
    PATH=/proc/boot:/sbin:/bin:/usr/bin:/usr/sbin:/usr/libexec
    LD_LIBRARY_PATH=/proc/boot:/lib:/usr/lib:/lib/dll
    procnto-smp-instr -v
}

[+script] .script = {
    SYSNAME=nto
    TERM=qansi
    procmgr_symlink ../../proc/boot/ldqnx-64.so.2 /usr/lib/ldqnx-64.so.2
    devc-serpl011 -b115200 -c174974400 -e -F -u1 0x21c0000,64
    waitfor /dev/ser1 4
    reopen /dev/ser1
    [+session] ksh &
}

[type=link] /bin/sh=/bin/ksh
[type=link] /dev/console=/dev/ser1
ldqnx-64.so.2=ldqnx-64.so.2
/lib/libc.so=libc.so
/bin/ksh=ksh
```

### 2. Multi-Stack `io-sock` with PnP Disabled and `qnxdev` Binding
```sh
# Start primary and alternative stacks
io-sock -m pci -d em
io-sock -o prefix=/alt -m phy -m pci

# Disable PCI PnP and bind a specific BDF to the /alt stack
sysctl qnx.pnp.pci=0
pci-tool -v
mount -T io-sock -o prefix=/alt qnxdev=pci0:0:25:0 devs-em.so
SOCK=/alt ifconfig
```

### 3. `smmuman` Configuration Using `syspage` `asinfo` Substitutions
```text
debug 2
smmu vtd require
allow smbs0 $asinfo_start{smbs0},$asinfo_length{smbs0},st
allow ahci  $asinfo_start{testMem},10M,st
device pci:0:18.0 smbs0
```
Start in `.script` before DMA drivers: `smmuman @/etc/myx86.smmu`.

### 4. QFS (`mkqfs qtsafefs` + `qtsafefsd`) Build, Verify, and Mount
```sh
mkqfs qtsafefs -B 16384 -H sha256 -S rsa-sha256 -K rsa_test_private_key.pem -o qtsafefs.img input.build
mkqfs qtsafefs -y -K rsa_test_public_key.pem qtsafefs.img
# On target (do not use mount):
qtsafefsd -o key=/proc/boot/pub.key,trusted,rollback=12 /dev/hd0t186 /myfs
```

## Reference Tables

### Boot Timing Measurement Techniques
| Boot Stage | Technique | Resolution | Notes |
|---|---|---|---|
| Pre-IPL | Hardware lines + digital scope | Nanoseconds | Measures reset/GPIO lines; no CPU code yet |
| IPL to pre-kernel | GPIO toggle + scope | Nanoseconds | Requires free GPIO pin in hardware |
| Startup to pre-kernel | `ClockCycles()` macro | Nanoseconds | Reads CPU counter directly where supported |
| Kernel running | `TraceEvent()` + `tracelogger` | Microseconds | Requires `procnto-smp-instr`; full system timeline |
| Kernel running | `ClockCycles()` / `time` | ns / ms | `ClockCycles()` measures wall time, not thread CPU time |
| Kernel running | `slogf()` / `slog2info` | Seconds | Sequence tracking only |

### Filesystem & Network Tuning Knobs
| Component | Option / Tunable | Purpose & Trade-off |
|---|---|---|
| `io-blk.so` | `cache=64M` (default `2M+2%`) | LRU block cache; tune between 64M and 128M |
| `io-blk.so` | `maxio`, `ra=min:max` | Raises I/O batch size and read-ahead; excessive `ra` evicts cache |
| `io-blk.so` | `thread=N` (def 8, max 256), `vnode=N` (def 1024) | Match `thread` >= worker count; raise `vnode` for stat-heavy scans |
| `fs-qnx6.so` | `dirgest` | Speeds large directory lookups (1k–10k files) at ~64 B RAM/entry |
| `io-sock` | `net.pf.states_hashsize`, `net.pf.source_nodes_hashsize` | Shrink from 131072/32768 via `-o config=` when PF is unused for faster boot |
| `io-sock` | `dev.<drv>.<n>.iflib.override_nrxqs` / `override_ntxqs` | Caps MSI-X interrupts & queue threads on high-CPU targets |
| `io-sock` | `dev.<drv>.<n>.iflib.rxtx_in_ist=0` | Moves Rx/Tx off IST to taskqueue when routing/bridging |

### `tracelogger` Operation Modes
| Option | Mode | Behavior |
|---|---|---|
| `-n num` | Iterations (default) | Logs `num` buffers per CPU and exits |
| `-s sec` | Time-based | Captures events for `sec` seconds (e.g., `tracelogger -n0 -s10` at boot) |
| `-c` | Continuous | Captures continuously until terminated |
| `-r` | Ring | Logs in kernel ring buffers; flushes on `SIGINT` or `TraceEvent(_NTO_TRACE_STOP)` |
| `-d1` | Daemon | Waits passively for application `TraceEvent(_NTO_TRACE_START)` (combine with `-E` to log all classes) |

## Worked Example
**Scenario**: Build a minimal bootable x86_64 IFS image, inspect its contents and per-process environment, and capture a filtered kernel trace using `tracelogger` and `traceprinter`.

1. **Create the minimal buildfile (`shell.bld`)**:
```text
[image=0x1400000]
[virtual=x86_64,bios +compress] boot = {
    startup-x86 -v
    PATH=/proc/boot
    LD_LIBRARY_PATH=/proc/boot
    procnto-smp-instr
}

[+script] startup-script = {
    display_msg Welcome to QNX OS 8.0 on x86_64!
    SYSNAME=nto
    TERM=qansi
    devc-ser8250 &
    reopen /dev/ser1
    [+session] sh &
}

[type=link] /bin/sh=/proc/boot/ksh
libc.so
libgcc_s.so.1
/usr/lib/ldqnx-64.so.2=ldqnx-64.so.2
libtracelog.so.1
devc-ser8250
ksh
pidin
tracelogger
```
2. **Build and verify the IFS on the host**:
```sh
mkifs shell.bld shell.ifs
dumpifs -vv shell.ifs
```
`dumpifs -vv` prints the `Startup-header`, `Image-header`, binary offsets, checksums, and exact environment variables passed to `devc-ser8250` and `sh`.
3. **Capture and decode a kernel trace on the target**:
Start `tracelogger` in daemon mode (`-d1`) limiting output to 3 buffers (`-n 3`) written to `all_classes.kev`, trigger tracing from an application (`all_classes`) that clears stale filters and starts logging, then decode with `traceprinter`:
```c
TraceEvent(_NTO_TRACE_DELALLCLASSES);
TraceEvent(_NTO_TRACE_CLRCLASSPID, _NTO_TRACE_KERCALL);
TraceEvent(_NTO_TRACE_SETALLCLASSESFAST);
TraceEvent(_NTO_TRACE_ADDALLCLASSES);
TraceEvent(_NTO_TRACE_START);
```
```sh
# Terminal 1
tracelogger -d1 -n 3 -f all_classes.kev
# Terminal 2
./all_classes
# Inspect captured events
traceprinter -f all_classes.kev | less
```
`traceprinter` dumps the header (`TRACE_CYCLES_PER_SEC`, `TRACE_TRACELOGGER_ARGS`) followed by `PROCCREATE_NAME`, `THCREATE`, `THRUNNING`, `KER_CALL`, and `COMM` lines ordered by CPU and timestamp.

## Key Takeaways
- Keep the primary IFS minimal: every unneeded file slows the flash-to-RAM copy before user space starts.
- Redirect console I/O (`reopen /dev/ser1`) and trim `-v` flags early so polled debug output does not stall interrupts.
- Start `dim` before `pci-server`, and start `smmuman` before any DMA-capable driver.
- Match `io-sock` client thread priority (default 21) and cap `iflib` Rx/Tx queues when scaling across many cores and NICs.
- Always reset SAT kernel trace filters (`_NTO_TRACE_DELALLCLASSES`) before starting a new trace because kernel trace configuration persists across runs.

## Connects To
- **Ch 2 (System Architecture)**: Microkernel IPC (`MsgSendv`/`MsgReceivev`), fixed-priority preemptive scheduling, resource manager path resolution, and Power-Safe (`fs-qnx6.so`) / QTD design.
- **Ch 5 (Programming)**: Writing custom resource managers, `startup-*` interactions, and `qcc` / `ldd` / `objdump` dependency inspection.
- **Ch 6 (System Security Guide)**: Process manager abilities (`PROCMGR_AID_TRACE`, `procmgr_ability()`), `secpolgenerate` for `plms -t` and `io-sock`, and trusted mounts.
- **Ch 7 (Utilities & Libraries)**: Full CLI option references for `mkifs`, `dumpifs`, `tracelogger`, `pidin`, and `slog2info`.
